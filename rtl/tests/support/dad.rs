// SPDX-License-Identifier: Apache-2.0
// Both tentative addresses share a solicited-node group, as on BoardFrance.
// Conflict handling must compare the complete 128-bit target.
const DAD_LL: u128 = 0xfe80_0000_0000_0000_004e_54ff_fe50_0001;
const DAD_GUA: u128 = 0x2001_0db8_0000_0001_0000_0000_0050_0001;
const DAD_GROUP: u128 = 0xff02_0000_0000_0000_0000_0001_ff50_0001;
const DAD_ALL: u128 = 0xff02_0000_0000_0000_0000_0000_0000_0001;

#[derive(Clone, Copy, Debug, Eq, PartialEq)]
enum DadEvent {
    Quiet,
    LinkFlap,
    OtherTarget,
    DuplicateNs,
    DuplicateNa,
    DuplicateGroupNa,
    BadChecksum,
}

fn dad_packet(target: u128, event: DadEvent) -> (Ip6Meta, Vec<u8>) {
    let advertisement = matches!(event, DadEvent::DuplicateNa | DadEvent::DuplicateGroupNa);
    let (src, dst, kind) = if advertisement {
        (
            target,
            if event == DadEvent::DuplicateGroupNa {
                DAD_GROUP
            } else {
                DAD_ALL
            },
            136,
        )
    } else {
        (0, DAD_GROUP, 135)
    };
    let mut msg = vec![kind, 0, 0, 0, 0, 0, 0, 0];
    msg.extend_from_slice(&target.to_be_bytes());
    if advertisement {
        msg.extend_from_slice(&[2, 1]);
        msg.extend_from_slice(&PEER_MAC.to_be_bytes()[2..]);
    }
    let mut pseudo = src.to_be_bytes().to_vec();
    pseudo.extend_from_slice(&dst.to_be_bytes());
    pseudo.extend_from_slice(&(msg.len() as u32).to_be_bytes());
    pseudo.extend_from_slice(&[0, 0, 0, 58]);
    pseudo.extend_from_slice(&msg);
    msg[2..4].copy_from_slice(&checksum(&pseudo).to_be_bytes());
    let meta = Ip6Meta {
        src: U::from(src),
        dst: U::from(dst),
        next: U::from(58u8),
        len: U::from(msg.len()),
        hop: U::from(255u8),
        eth_src: U::from(PEER_MAC),
        multicast: Bit::One,
        rx_ts: U::from(0u8),
        rx_epoch: U::from(0u8),
    };
    (meta, msg)
}

// Each step specifies one actual TX probe and the usable address mask only
// after its complete response window. Bit 0 is link-local, bit 1 global.
fn check_dad(transmits: u8, global: bool, probes: &[(u128, DadEvent, u128)]) {
    use ntp_fpga::arp::{ArpTiming, Sim};
    use ntp_fpga::icmpv6_32::Icmpv6Word32With;

    let (mt, mr) = chan();
    let (pt, pr) = chan();
    let (_rt, rr) = chan();
    let (ht, hr) = chan();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let (lt, lr) = chan();
    let (beat, _beat) = signal();
    let (dst, _dst) = signal();
    let (result, outcome) = signal();
    let (flight, _held) = signal();
    let (status, usable) = signal();
    let (sfd_o, sfd) = signal();
    let (link, online) = signal();
    let mut dut = Icmpv6Word32With::<Sim>::default();
    let mut sim = Running::new(cosim::replay_run!(
        dut,
        (
            mr,
            pr,
            tie(U::from(DAD_LL)),
            tie(U::from(DAD_GUA)),
            tie(Bit::from_bool(global)),
            tie(U::from(LOCAL_MAC)),
            rr,
            sfd,
            online,
            tie(U::from(transmits)),
            tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8)),
        ),
        (ht, ot, lt, beat, dst, result, flight, status, signal::<U<3>, DefaultClock>().0)
    ));
    let mut step = || {
        sim.cycle();
        // DAD must neither complete a client lookup nor learn a neighbor.
        assert_eq!(outcome.get().raw(), 0);
        assert!(lr.peek().is_none());
    };
    let silent = |mask| {
        assert_eq!(usable.get().raw(), mask);
        assert!(hr.peek().is_none() && or.peek().is_none());
    };
    link.set(Bit::Zero);
    for _ in 0..2 * Sim::ND_TIMEOUT {
        step();
        silent(0);
    }
    link.set(Bit::One);
    let mut launch = Bit::Zero;
    let mut mask = 0;
    for &(target, event, next_mask) in probes {
        let header = (0..64)
            .find_map(|_| {
                step();
                assert_eq!(usable.get().raw(), mask);
                hr.recv()
            })
            .unwrap_or_else(|| panic!("missing DAD NS for {target:x}"));
        assert_eq!(header.src_ip.raw(), 0);
        assert_eq!(header.dst_ip.raw(), DAD_GROUP);
        assert_eq!(header.dst_mac.raw(), 0x3333_ff50_0001);
        assert_eq!(
            (header.next.raw(), header.hop.raw(), header.len.raw()),
            (58, 255, 24)
        );

        // Stall the two-word queue before the last word can be accepted.
        for _ in 0..2 * Sim::ND_TIMEOUT {
            step();
            assert_eq!(usable.get().raw(), mask);
            assert!(hr.peek().is_none());
        }
        let mut bytes = vec![];
        for _ in 0..12 {
            if let Some(word) = or.recv() {
                assert_eq!(word.keep.raw(), 15);
                assert!(!word.err.to_bool());
                append(&mut bytes, word);
                assert_eq!(word.last.to_bool(), bytes.len() == 24);
            }
            step();
            assert_eq!(usable.get().raw(), mask);
            assert!(hr.peek().is_none());
        }
        assert_eq!(bytes, dad_packet(target, DadEvent::Quiet).1);
        // Even a completely drained probe has not yet left the MAC.
        for _ in 0..2 * Sim::ND_TIMEOUT {
            step();
            silent(mask);
        }
        launch = !launch;
        sfd_o.set(launch);

        let input = match event {
            DadEvent::Quiet | DadEvent::LinkFlap => None,
            _ => {
                let address = if event == DadEvent::OtherTarget {
                    target ^ (1 << 72)
                } else {
                    target
                };
                let (meta, mut packet) = dad_packet(address, event);
                if event == DadEvent::BadChecksum {
                    packet[2] ^= 1;
                }
                Some((meta, words(&packet, false)))
            }
        };
        // Count from the actual SFD toggle, not from metadata or last word.
        for elapsed in 0..Sim::ND_TIMEOUT {
            if event == DadEvent::LinkFlap {
                link.set(Bit::from_bool(!(40..80).contains(&elapsed)));
            }
            if let Some((meta, payload)) = &input {
                if elapsed == 40 {
                    assert!(mt.ready().to_bool());
                    mt.send(*meta);
                }
                if let Some(word) = elapsed
                    .checked_sub(40)
                    .and_then(|i| payload.get(i as usize))
                {
                    assert!(pt.ready().to_bool());
                    pt.send(*word);
                }
            }
            step();
            silent(mask);
        }
        // Allow for the synchronizer and the registered status output.
        for _ in 0..8 {
            if usable.get().raw() == next_mask {
                break;
            }
            step();
            assert!(hr.peek().is_none() && or.peek().is_none());
        }
        assert_eq!(
            usable.get().raw(),
            next_mask,
            "target={target:x}, {event:?}"
        );
        mask = next_mask;
    }
    for _ in 0..2 * Sim::ND_TIMEOUT {
        step();
        silent(mask);
    }
}

#[test]
fn dad_waits_for_each_sfd_and_full_response_interval_before_assignment() {
    check_dad(
        2,
        true,
        &[
            (DAD_LL, DadEvent::Quiet, 0),
            (DAD_LL, DadEvent::Quiet, 1),
            (DAD_GUA, DadEvent::Quiet, 1),
            (DAD_GUA, DadEvent::Quiet, 3),
        ],
    );
}

#[test]
fn dad_rechecks_link_local_after_interrupted_wait_without_probing_disabled_global() {
    check_dad(
        1,
        false,
        &[
            (DAD_LL, DadEvent::LinkFlap, 0),
            (DAD_LL, DadEvent::Quiet, 1),
        ],
    );
}

#[test]
fn dad_conflicts_disable_only_the_affected_scope() {
    for conflict in [
        DadEvent::DuplicateNs,
        DadEvent::DuplicateNa,
        DadEvent::DuplicateGroupNa,
    ] {
        check_dad(1, true, &[(DAD_LL, conflict, 0)]);
        check_dad(
            1,
            true,
            &[(DAD_LL, DadEvent::Quiet, 1), (DAD_GUA, conflict, 1)],
        );
    }
}

#[test]
fn dad_requires_a_valid_checksum_and_an_exact_target_match() {
    check_dad(
        1,
        true,
        &[
            (DAD_LL, DadEvent::OtherTarget, 1),
            (DAD_GUA, DadEvent::BadChecksum, 3),
        ],
    );
}
