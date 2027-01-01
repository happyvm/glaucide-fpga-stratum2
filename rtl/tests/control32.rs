//! Direct word-stream coverage of the native ARP and echo engines.
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use cosim::Running;
use ntp_fpga::arp32::ArpWord32;
use ntp_fpga::eth_rx::EthMeta;
use ntp_fpga::icmp_echo32::IcmpEcho32;
use ntp_fpga::icmpv6_32::Icmpv6Word32;
use ntp_fpga::ipv4_rx::IpMeta;
use ntp_fpga::ipv6_rx::Ip6Meta;
use ntp_fpga::stream32::FrameWord32;
use txhdl::comp::{chan, signal, tie, DefaultClock, Unit};
use txhdl::types::{Bit, U};

fn words(bytes: &[u8], error: bool) -> Vec<FrameWord32> {
    bytes
        .chunks(4)
        .enumerate()
        .map(|(i, part)| {
            let mut data = [0; 4];
            data[..part.len()].copy_from_slice(part);
            let last = (i + 1) * 4 >= bytes.len();
            FrameWord32 {
                data: U::from(u32::from_be_bytes(data)),
                keep: U::from((15u8 << (4 - part.len())) & 15),
                last: Bit::from_bool(last),
                err: Bit::from_bool(last && error),
            }
        })
        .collect()
}

fn append(bytes: &mut Vec<u8>, word: FrameWord32) {
    let data = (word.data.raw() as u32).to_be_bytes();
    let valid = word.keep.raw().count_ones() as usize;
    bytes.extend_from_slice(&data[..valid]);
}

fn checksum(bytes: &[u8]) -> u16 {
    let mut total = 0u32;
    for pair in bytes.chunks(2) {
        total += u16::from_be_bytes([pair[0], pair.get(1).copied().unwrap_or(0)]) as u32;
        total = (total & 0xffff) + (total >> 16);
    }
    !(total as u16)
}

const LOCAL_MAC: u64 = 0x0200_0000_0001;
const PEER_MAC: u64 = 0x0200_0000_0002;
const LOCAL_IP: u32 = 0xc0000201;
const PEER_IP: u32 = 0xc0000202;

#[test]
fn arp_replies_with_seven_full_words_and_rejects_truncated_headers() {
    let mut request = vec![0, 1, 8, 0, 6, 4, 0, 1];
    request.extend_from_slice(&PEER_MAC.to_be_bytes()[2..]);
    request.extend_from_slice(&PEER_IP.to_be_bytes());
    request.extend_from_slice(&[0; 6]);
    request.extend_from_slice(&LOCAL_IP.to_be_bytes());
    let mut expected = vec![0, 1, 8, 0, 6, 4, 0, 2];
    expected.extend_from_slice(&LOCAL_MAC.to_be_bytes()[2..]);
    expected.extend_from_slice(&LOCAL_IP.to_be_bytes());
    expected.extend_from_slice(&PEER_MAC.to_be_bytes()[2..]);
    expected.extend_from_slice(&PEER_IP.to_be_bytes());
    for length in 24..=28 {
        let (mt, mr) = chan::<EthMeta, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (_rt, rr) = chan::<U<32>, DefaultClock>();
        let (_lt, lr) = chan::<U<32>, DefaultClock>();
        let (ht, hr) = chan();
        let (ot, or) = chan::<FrameWord32, DefaultClock>();
        let (st, _sr) = chan();
        let mut dut = ArpWord32::default();
        let mut sim = Running::new(cosim::replay_run!(
            dut,
            (
                mr,
                pr,
                tie(U::from(LOCAL_MAC)),
                tie(U::from(LOCAL_IP)),
                rr,
                lr,
                tie(Bit::Zero)
            ),
            (ht, ot, st)
        ));
        mt.send(EthMeta {
            rx_epoch: U::from(0u8),
            dst: U::from(0xffffffffffffu64),
            src: U::from(PEER_MAC),
            ethertype: U::from(0x0806u16),
            multicast: Bit::One,
            ts: U::from(0u8),
        });
        let input = words(&request[..length], false);
        let mut i = 0;
        let mut bytes = vec![];
        let mut headers = 0;
        for cycle in 0..80 {
            if i < input.len() && pt.ready().to_bool() {
                pt.send(input[i]);
                i += 1;
            }
            if hr.recv().is_some() {
                headers += 1;
            }
            if cycle % 3 != 1 {
                if let Some(word) = or.recv() {
                    assert_eq!(word.keep.raw(), 15);
                    assert!(!word.err.to_bool());
                    append(&mut bytes, word);
                    assert_eq!(word.last.to_bool(), bytes.len() == 28);
                }
            }
            sim.cycle();
        }
        assert_eq!(headers, usize::from(length == 28));
        assert_eq!(
            bytes,
            if length == 28 {
                expected.clone()
            } else {
                vec![]
            }
        );
    }
}

#[test]
fn ipv4_echo_all_final_lanes_survive_output_stalls() {
    for len in 8..12 {
        for corrupt in [false, true] {
            let mut input = vec![8, 0, 0, 0, 1, 2, 3, 4];
            input.extend((8..len).map(|i| i as u8));
            let ck = checksum(&input);
            input[2..4].copy_from_slice(&ck.to_be_bytes());
            if corrupt {
                input[len - 1] ^= 1;
            }
            let mut expected = input.clone();
            expected[0] = 0;
            expected[2..4].fill(0);
            let ck = checksum(&expected);
            expected[2..4].copy_from_slice(&ck.to_be_bytes());
            let (mt, mr) = chan::<IpMeta, DefaultClock>();
            let (pt, pr) = chan::<FrameWord32, DefaultClock>();
            let (ht, hr) = chan();
            let (ot, or) = chan::<FrameWord32, DefaultClock>();
            let (beat, _beat) = signal::<U<39>, DefaultClock>();
            let (dst, _dst) = signal::<U<128>, DefaultClock>();
            let mut dut = IcmpEcho32::default();
            let mut sim = Running::new(cosim::replay_run!(dut, (mr, pr), (ht, ot, beat, dst)));
            mt.send(IpMeta {
                rx_epoch: U::from(0u8),
                src: U::from(PEER_IP),
                dst: U::from(LOCAL_IP),
                proto: U::from(1u8),
                len: U::from(len),
                eth_src: U::from(PEER_MAC),
                ttl: U::from(64u8),
                rx_ts: U::from(0u8),
            });
            let input = words(&input, false);
            let mut i = 0;
            let mut output = vec![];
            let mut err = false;
            let mut headers = 0;
            for cycle in 0..40 {
                if i < input.len() && pt.ready().to_bool() {
                    pt.send(input[i]);
                    i += 1;
                }
                if hr.recv().is_some() {
                    headers += 1;
                }
                if cycle > 6 && cycle % 2 == 0 {
                    if let Some(word) = or.recv() {
                        err |= word.err.to_bool();
                        append(&mut output, word);
                    }
                }
                sim.cycle();
            }
            assert_eq!(headers, 1);
            assert_eq!(err, corrupt);
            assert_eq!(output.len(), len);
            if !corrupt {
                assert_eq!(output, expected);
            }
        }
    }
}

#[test]
fn ipv6_echo_preserves_an_odd_final_word() {
    const SRC: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0002;
    const DST: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0001;
    let mut input = vec![128, 0, 0, 0, 1, 2, 3, 4, 5];
    let mut pseudo = SRC.to_be_bytes().to_vec();
    pseudo.extend_from_slice(&DST.to_be_bytes());
    pseudo.extend_from_slice(&(input.len() as u32).to_be_bytes());
    pseudo.extend_from_slice(&[0, 0, 0, 58]);
    let mut request = pseudo.clone();
    request.extend_from_slice(&input);
    input[2..4].copy_from_slice(&checksum(&request).to_be_bytes());
    let mut expected = input.clone();
    expected[0] = 129;
    expected[2..4].fill(0);
    pseudo.extend_from_slice(&expected);
    expected[2..4].copy_from_slice(&checksum(&pseudo).to_be_bytes());
    let (mt, mr) = chan::<Ip6Meta, DefaultClock>();
    let (pt, pr) = chan::<FrameWord32, DefaultClock>();
    let (_rt, rr) = chan::<U<128>, DefaultClock>();
    let (ht, hr) = chan();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let (lt, _lr) = chan();
    let (beat, _beat) = signal::<U<39>, DefaultClock>();
    let (dst, _dst) = signal::<U<128>, DefaultClock>();
    let (result, _result) = signal();
    let (flight, _flight) = signal();
    let mut dut = Icmpv6Word32::default();
    let mut sim = Running::new(cosim::replay_run!(
        dut,
        (
            mr,
            pr,
            tie(U::from(DST)),
            tie(U::from(0u8)),
            tie(Bit::Zero),
            tie(U::from(LOCAL_MAC)),
            rr,
            tie(Bit::Zero), tie(Bit::Zero), tie(U::<8>::from(0u8)),
            tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8))
        ),
        (ht, ot, lt, beat, dst, result, flight, signal::<U<2>, DefaultClock>().0, signal::<U<3>, DefaultClock>().0)
    ));
    mt.send(Ip6Meta {
        rx_epoch: U::from(0u8),
        src: U::from(SRC),
        dst: U::from(DST),
        next: U::from(58u8),
        len: U::from(input.len()),
        hop: U::from(64u8),
        eth_src: U::from(PEER_MAC),
        multicast: Bit::Zero,
        rx_ts: U::from(0u8),
    });
    let input = words(&input, false);
    let mut i = 0;
    let mut output = vec![];
    let mut headers = 0;
    for cycle in 0..40 {
        if i < input.len() && pt.ready().to_bool() {
            pt.send(input[i]);
            i += 1;
        }
        if hr.recv().is_some() {
            headers += 1;
        }
        if cycle > 5 {
            if let Some(word) = or.recv() {
                assert!(!word.err.to_bool());
                append(&mut output, word);
            }
        }
        sim.cycle();
    }
    assert_eq!(headers, 1);
    assert_eq!(output, expected);
}

fn check_ns_timeouts(queued: bool, stall_last: bool) {
    use ntp_fpga::arp::{ArpTiming, Sim};
    use ntp_fpga::icmpv6_32::Icmpv6Word32With;

    const LOCAL: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0001;
    const FIRST: u128 = 0xfe80_0000_0000_0000_1122_3344_5566_7788;
    const OTHER: u128 = 0xfe80_0000_0000_0000_9988_7766_5544_3322;
    let (_mt, mr) = chan();
    let (_pt, pr) = chan();
    let (rt, rr) = chan();
    let (ht, hr) = chan();
    let (ot, or) = chan::<FrameWord32, DefaultClock>();
    let (lt, lr) = chan();
    let (beat, _beat) = signal();
    let (dst, _dst) = signal();
    let (result, outcome) = signal();
    let (flight, held) = signal();
    let (sfd_o, sfd) = signal();
    let mut launch = Bit::Zero;
    let mut dut = Icmpv6Word32With::<Sim>::default();
    let (attempts, waiting, in_flight, timeout, word) =
        (dut.attempts, dut.waiting, dut.in_flight, dut.timeout, dut.output_word);
    let mut sim = Running::new(cosim::replay_run!(
        dut,
        (
            mr,
            pr,
            tie(U::from(LOCAL)),
            tie(U::from(0u8)),
            tie(Bit::Zero),
            tie(U::from(LOCAL_MAC)),
            rr,
            sfd, tie(Bit::Zero), tie(U::<8>::from(0u8)),
            tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8))
        ),
        (ht, ot, lt, beat, dst, result, flight, signal::<U<2>, DefaultClock>().0, signal::<U<3>, DefaultClock>().0)
    ));
    let drain = |bytes: &mut Vec<u8>| {
        if let Some(w) = or.recv() {
            assert_eq!(w.keep.raw(), 15);
            assert!(!w.err.to_bool());
            append(bytes, w);
            assert_eq!(w.last.to_bool(), bytes.len() == 32);
        }
    };
    rt.send(U::from(FIRST));
    let targets = [FIRST, if queued { OTHER } else { FIRST }];
    for (round, target) in targets.into_iter().enumerate() {
        let group = 0xff02_0000_0000_0000_0000_0001_ff00_0000 | (target & 0xff_ffff);
        for n in 1..=3u128 {
            let mut headers = 0;
            let mut bytes = vec![];
            let mut hold = if stall_last && round == 0 && n == 3 {
                2 * Sim::ND_TIMEOUT
            } else {
                0
            };
            for _ in 0..hold + 40 {
                if let Some(h) = hr.recv() {
                    headers += 1;
                    assert_eq!((h.src_ip.raw(), h.dst_ip.raw()), (LOCAL, group));
                    assert_eq!((h.next.raw(), h.hop.raw(), h.len.raw()), (58, 255, 32));
                }
                // Leave words 6 and 7 in the two-entry output channel.
                // Word 8 must remain at the producer for the entire stall.
                if hold > 0 && bytes.len() == 20 {
                    if word.get().raw() == 7 {
                        assert_eq!(attempts.get().raw(), n - 1);
                        assert!(!waiting.get().to_bool());
                        hold -= 1;
                    }
                } else {
                    drain(&mut bytes);
                }
                sim.cycle();
                assert!(lr.peek().is_none());
                assert_eq!(outcome.get().raw(), 0);
                if waiting.get().to_bool() {
                    break;
                }
                assert_eq!(attempts.get().raw(), n - 1);
            }
            assert_eq!(hold, 0);
            assert_eq!(headers, 1);
            if queued && round == 0 && n == 1 {
                assert!(rt.ready().to_bool());
                rt.send(U::from(OTHER));
            }
            // Even after the last word is drained, TX may be stopped for
            // longer than a full interval. No retry or failure is due yet.
            let delay = if queued { 2 * Sim::ND_TIMEOUT } else { 4 };
            for _ in 0..delay {
                assert!(waiting.get().to_bool() && in_flight.get().to_bool());
                assert_eq!(attempts.get().raw(), n - 1);
                assert_eq!(timeout.get().raw(), 0);
                assert_eq!(outcome.get().raw(), 0);
                assert!(hr.recv().is_none() && lr.peek().is_none());
                drain(&mut bytes);
                sim.cycle();
                assert!(held.get().to_bool());
            }
            assert_eq!(bytes.len(), 32);
            launch = !launch;
            sfd_o.set(launch);
            for _ in 0..8 {
                if !in_flight.get().to_bool() {
                    break;
                }
                assert_eq!(attempts.get().raw(), n - 1);
                assert_eq!(timeout.get().raw(), 0);
                sim.cycle();
            }
            assert!(!in_flight.get().to_bool());
            // The producer must now count exactly one full interval,
            // including the final response window after the third SFD.
            for elapsed in 0..Sim::ND_TIMEOUT {
                assert!(waiting.get().to_bool());
                assert_eq!(attempts.get().raw(), n);
                assert_eq!(timeout.get().raw(), u128::from(elapsed));
                assert_eq!(outcome.get().raw(), 0);
                assert!(hr.recv().is_none() && lr.peek().is_none());
                assert!(or.peek().is_none());
                sim.cycle();
                assert!(!held.get().to_bool());
            }
            assert_eq!(&bytes[..2], &[135, 0]);
            assert_eq!(&bytes[8..24], &target.to_be_bytes());
            assert_eq!(&bytes[24..26], &[1, 1]);
            assert_eq!(&bytes[26..], &LOCAL_MAC.to_be_bytes()[2..]);
            let mut pseudo = LOCAL.to_be_bytes().to_vec();
            pseudo.extend_from_slice(&group.to_be_bytes());
            pseudo.extend_from_slice(&[0, 0, 0, 32, 0, 0, 0, 58]);
            pseudo.extend_from_slice(&bytes);
            assert_eq!(checksum(&pseudo), 0);
            assert!(!waiting.get().to_bool());
            assert_eq!(outcome.get().raw(), if n == 3 { 2 } else { 0 });
        }
        assert_eq!(attempts.get().raw(), 0);
        if queued && round == 0 {
            continue;
        }
        // A terminal result is one pulse. No fourth request can follow
        // without an explicit new command, even for the same target.
        for _ in 0..2 * Sim::ND_TIMEOUT {
            sim.cycle();
            assert_eq!(outcome.get().raw(), 0);
            assert!(hr.peek().is_none() && or.peek().is_none() && lr.peek().is_none());
        }
        if round == 0 {
            assert!(rt.ready().to_bool());
            rt.send(U::from(FIRST));
        }
    }
}

#[test]
fn nd_three_solicitations_wait_for_final_timeout_and_rearm_on_command() {
    check_ns_timeouts(false, false);
}

#[test]
fn nd_queued_target_waits_for_the_first_resolution_to_finish() {
    check_ns_timeouts(true, false);
}

#[test]
fn nd_blocked_last_word_does_not_start_the_final_timeout() {
    check_ns_timeouts(false, true);
}

#[test]
fn ntp_application_receives_checked_udp_errors_with_the_original_tuple() {
    use ntp_fpga::ntp_icmp::NtpIcmp;
    use txhdl::comp::join2;

    const LOCAL6: u128 = 0x2001_0db8_0001_0002_0003_0004_0005_0006;
    const PEER6: u128 = 0x2001_0db8_0011_0012_0013_0014_0015_0016;
    const ROUTER6: u128 = 0xfe80_0000_0000_0000_0000_0000_0000_0001;
    let (m4, i4) = chan::<IpMeta, DefaultClock>();
    let (m6, i6) = chan::<Ip6Meta, DefaultClock>();
    let (p4, w4) = chan::<FrameWord32, DefaultClock>();
    let (p6, w6) = chan::<FrameWord32, DefaultClock>();
    let (h4, oh4) = chan();
    let (h6, oh6) = chan();
    let (o4, op4) = chan();
    let (o6, op6) = chan();
    let (l6, ol6) = chan();
    let (_resolve, nr) = chan();
    let (tap4, beat4) = signal();
    let (tap6, beat6) = signal();
    let (dst4, local4) = signal();
    let (result, _result) = signal();
    let (flight, _flight) = signal();
    let (dst6, local6) = signal();
    let mut ic4 = IcmpEcho32::default();
    let mut ic6 = Icmpv6Word32::default();
    let mut app4 = NtpIcmp::<false>::default();
    let mut app6 = NtpIcmp::<true>::default();
    let app = |t: &NtpIcmp<false>| {
        (
            t.error_count,
            t.notice,
            t.last_ports,
            t.last_local,
            t.last_remote,
            t.last_kind,
            t.last_info,
        )
    };
    let s4 = app(&app4);
    let s6 = (
        app6.error_count,
        app6.notice,
        app6.last_ports,
        app6.last_local,
        app6.last_remote,
        app6.last_kind,
        app6.last_info,
    );
    let mut sim = Running::new(join2(
        join2(
            cosim::replay_run!(ic4, (i4, w4), (h4, o4, tap4, dst4)),
            cosim::replay_run!(
                ic6,
                (
                    i6,
                    w6,
                    tie(U::from(LOCAL6)),
                    tie(U::from(0u8)),
                    tie(Bit::Zero),
                    tie(U::from(LOCAL_MAC)),
                    nr,
                    tie(Bit::Zero), tie(Bit::Zero), tie(U::<8>::from(0u8)),
                    tie(Bit::Zero), tie(U::<128>::from(0u8)), tie(U::<48>::from(0u8))
                ),
                (h6, o6, l6, tap6, dst6, result, flight, signal::<U<2>, DefaultClock>().0, signal::<U<3>, DefaultClock>().0)
            ),
        ),
        join2(app4.run((beat4, local4), ()), app6.run((beat6, local6), ())),
    ));
    for v6 in [false, true] {
        let local = if v6 { LOCAL6 } else { LOCAL_IP as u128 };
        let remote = if v6 { PEER6 } else { PEER_IP as u128 };
        let (count, notice, ports, src, dst, kind, info) = if v6 { s6 } else { s4 };
        let mut delivered = 0;
        for (case, error) in [
            ("truncated", 1),
            ("bad checksum", 2),
            ("wrong address", 3),
            ("other transport", 4),
            ("other port", 1),
            ("frame error", 2),
            ("bad UDP length", 3),
            ("bad IP header", 4),
            ("server", 1),
            ("poll", 2),
            ("ports only", 3),
            ("long", 4),
            ("unknown", 101),
        ] {
            let typ = if v6 || error == 101 {
                error
            } else {
                [0, 3, 5, 11, 12][error as usize]
            };
            let mut msg = vec![typ, 0, 0, 0, 0, 0, 5, 0];
            let proto = if case == "other transport" { 6 } else { 17 };
            let from = local ^ u128::from(case == "wrong address");
            if v6 {
                msg.extend_from_slice(&[0x60, 0, 0, 0, 0, 56, proto, 64]);
                msg.extend_from_slice(&from.to_be_bytes());
                msg.extend_from_slice(&remote.to_be_bytes());
            } else {
                msg.extend_from_slice(&[0x45, 0, 0, 76, 0, 0, 0x40, 0, 64, proto, 0, 0]);
                msg.extend_from_slice(&(from as u32).to_be_bytes());
                msg.extend_from_slice(&PEER_IP.to_be_bytes());
                let ip_ck = checksum(&msg[8..]);
                msg[18..20].copy_from_slice(&ip_ck.to_be_bytes());
            }
            if case == "bad IP header" {
                msg[8] ^= 0x10;
            }
            let tuple: u32 = match case {
                "other port" => 0x1234_007b,
                "server" => 0x007b_ac11,
                _ => 0xddee_007b,
            };
            msg.extend_from_slice(&tuple.to_be_bytes());
            if case == "truncated" {
                msg.pop();
            } else if case != "ports only" {
                msg.extend_from_slice(&[0, if case == "bad UDP length" { 55 } else { 56 }, 1, 2]);
                if case == "long" {
                    msg.extend_from_slice(&[0x39; 47]);
                }
            }
            let mut sum = vec![];
            if v6 {
                sum.extend_from_slice(&ROUTER6.to_be_bytes());
                sum.extend_from_slice(&local.to_be_bytes());
                sum.extend_from_slice(&(msg.len() as u32).to_be_bytes());
                sum.extend_from_slice(&[0, 0, 0, 58]);
                m6.send(Ip6Meta {
                    src: U::from(ROUTER6),
                    dst: U::from(local),
                    next: U::from(58u8),
                    len: U::from(msg.len()),
                    ..Default::default()
                });
            } else {
                m4.send(IpMeta {
                    src: U::from(0xc00002feu32),
                    dst: U::from(LOCAL_IP),
                    proto: U::from(1u8),
                    len: U::from(msg.len()),
                    ..Default::default()
                });
            }
            sum.extend_from_slice(&msg);
            let ck = checksum(&sum) ^ u16::from(case == "bad checksum");
            msg[2..4].copy_from_slice(&ck.to_be_bytes());
            let stream = words(&msg, case == "frame error");
            let mut idx = 0;
            let mut events = 0;
            let tx = if v6 { &p6 } else { &p4 };
            for cycle in 0..96 {
                if idx < stream.len() && tx.ready().to_bool() && (cycle * 17 + idx * 3) % 11 < 8 {
                    tx.send(stream[idx]);
                    idx += 1;
                }
                sim.cycle();
                events += usize::from(notice.get().to_bool());
                assert!(oh4.recv().is_none() && oh6.recv().is_none() && ol6.recv().is_none());
                assert!(op4.recv().is_none() && op6.recv().is_none());
            }
            assert_eq!(idx, stream.len());
            let ok = matches!(case, "server" | "poll" | "ports only" | "long")
                || (case == "unknown" && v6);
            assert_eq!(events, usize::from(ok), "IPv6={v6} {case}");
            delivered += events;
            assert_eq!(count.get().raw(), delivered as u128);
            if ok {
                assert_eq!((src.get().raw(), dst.get().raw()), (local, remote));
                assert_eq!(ports.get().raw(), tuple as u128);
                assert_eq!(kind.get().raw(), (typ as u128) << 8);
                assert_eq!(info.get().raw(), 1280);
            }
        }
    }
}

include!("support/dad.rs");
