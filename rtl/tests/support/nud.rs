// SPDX-License-Identifier: Apache-2.0
// Accelerate both timers independently. An early SFD or a counter driven
// from the one-second divider would be visible at these boundaries.
const SECOND: usize = 32;
const DELAY: usize = 5 * SECOND;
const RETRANS: usize = 43;
const RX_IDLE: u8 = 4;
const HIT: (bool, u64, bool) = (true, AA_MAC, false);

#[derive(Default)]
struct NudSpeed;

impl ntp_fpga::arp::ArpTiming for NudSpeed {
    const TIMEOUT: u64 = 300;
    const ND_TIMEOUT: u64 = RETRANS as u64;
    const AGE_CYCLES: u64 = SECOND as u64;
}

#[derive(Default)]
struct NudScript<'a> {
    events: &'a [(usize, NdLearn)],
    lookups: &'a [(usize, u128)],
    flush: &'a [usize],
    uses: &'a [usize],
    /// ICMPv6 accepted the offer it saw on the previous cycle.
    accept: &'a [usize],
    /// Physical departures are independent of acceptance by ICMPv6.
    sfd: &'a [usize],
    receiving: std::ops::Range<usize>,
    cycles: usize,
    rsp_gap: usize,
}

#[derive(Default)]
struct NudResult {
    rsp: Vec<(bool, u64, bool)>,
    /// First cycle, IP and MAC of each continuous offer.
    offers: Vec<(usize, u128, u64)>,
    accepted: Vec<(u128, u64)>,
}

fn run_nud<T: ntp_fpga::arp::ArpTiming>(s: NudScript<'_>) -> NudResult {
    let (fl_o, fl) = signal::<Bit, DefaultClock>();
    let (lt, lr) = chan::<NdLearn, DefaultClock>();
    let (kt, kr) = chan::<U<128>, DefaultClock>();
    let (st, sr) = chan::<NdEntry, DefaultClock>();
    let (used_o, used) = signal::<Bit, DefaultClock>();
    let (status_o, status) = signal::<U<3>, DefaultClock>();
    let (valid_o, valid) = signal::<Bit, DefaultClock>();
    let (addr_o, addr) = signal::<U<128>, DefaultClock>();
    let (dst_o, dst) = signal::<U<48>, DefaultClock>();
    let mut dut = ntp_fpga::nbr_cache::NbrCacheWith::<T>::default();
    let mut sim = Running::new(crate::cosim::replay_run!(
        dut,
        (lr, kr, fl, used, status),
        (st, valid_o, addr_o, dst_o),
    ));
    let (mut li, mut ki) = (0, 0);
    let mut out = NudResult::default();
    let mut offered = None;
    for t in 0..s.cycles {
        let accept = s.accept.contains(&t);
        if accept {
            out.accepted.push(offered.expect("ack without probe"));
        }
        let idle = if s.receiving.contains(&t) { 0 } else { RX_IDLE };
        status_o.set(U::<3>::from(
            idle | (s.sfd.contains(&t) as u8) << 1 | accept as u8,
        ));
        fl_o.set(Bit::from_bool(s.flush.contains(&t)));
        used_o.set(Bit::from_bool(s.uses.contains(&t)));
        if li < s.events.len() && t >= s.events[li].0 && lt.ready().to_bool() {
            lt.send(s.events[li].1);
            li += 1;
        }
        if ki < s.lookups.len() && t >= s.lookups[ki].0 && kt.ready().to_bool() {
            kt.send(U::<128>::from(s.lookups[ki].1));
            ki += 1;
        }
        if s.rsp_gap == 0 || t % (s.rsp_gap + 1) == 0 {
            if let Some(r) = sr.recv() {
                out.rsp.push(response(r));
            }
        }
        sim.cycle();
        let probe = valid
            .get()
            .to_bool()
            .then(|| (addr.get().raw(), dst.get().raw() as u64));
        if let Some((ip, mac)) = probe {
            if probe != offered {
                out.offers.push((t, ip, mac));
            }
        }
        offered = probe;
    }
    assert_eq!(li, s.events.len());
    assert_eq!(out.rsp.len(), s.lookups.len());
    out
}

fn provisional(ip: u128, mac: u64) -> NdLearn {
    NdLearn {
        stale: Bit::One,
        ..resolved(ip, mac)
    }
}

#[test]
fn nud_feedback_delivers_each_sample_exactly_one_cycle_later() {
    use ntp_fpga::nbr_cache::{NudEvents, NudFeedback};

    let (used_o, used) = signal::<Bit, DefaultClock>();
    let (status_o, status) = signal::<U<3>, DefaultClock>();
    let (tx, rx) = chan::<U<4>, DefaultClock>();
    let (seen_used_o, seen_used) = signal::<Bit, DefaultClock>();
    let (seen_status_o, seen_status) = signal::<U<3>, DefaultClock>();
    let mut feedback = NudFeedback::default();
    let mut events = NudEvents::default();
    let mut sim = Running::new(join2(
        crate::cosim::replay_run!(feedback, (used, status), tx),
        crate::cosim::replay_run!(events, rx, (seen_used_o, seen_status_o)),
    ));
    // Alternate the use bit on every cycle, exercise all status-bit
    // combinations, then drain the last sample. The first output is empty.
    let mut previous = (false, 0);
    for t in 0..=16u8 {
        let current = (t % 2 == 0, (t / 2) % 8);
        used_o.set(Bit::from_bool(current.0));
        status_o.set(U::<3>::from(current.1));
        sim.cycle();
        assert_eq!(
            (seen_used.get().to_bool(), seen_status.get().raw() as u8),
            previous
        );
        previous = current;
    }
}

#[test]
fn nud_reachable_ages_to_stale_and_waits_for_use() {
    // All four banks stay REACHABLE for at least 15 seconds. After 45
    // seconds, an unused entry remains silent and can still be selected.
    for index in 0..4 {
        let events: Vec<_> = (0..4)
            .map(|k| (4 * k, resolved(ip(k as u128), AA_MAC + k as u64)))
            .collect();
        let addr = ip(index);
        let mac = AA_MAC + index as u64;
        let first = 14 * SECOND;
        let second = 60 * SECOND;
        let trace = run_nud::<NudSpeed>(NudScript {
            events: &events,
            lookups: &[(first - 4, addr), (46 * SECOND, addr), (second - 4, addr)],
            uses: &[first, second],
            cycles: second + DELAY + 8,
            ..Default::default()
        });
        assert_eq!(trace.rsp, [(true, mac, false); 3]);
        assert_eq!(trace.offers, [(second + DELAY, addr, mac)]);
    }
}

#[test]
fn nud_use_belongs_to_the_last_hit_and_cannot_follow_a_mac_change() {
    let replacement = NdLearn {
        update: Bit::One,
        ..provisional(PEER, PEER_MAC)
    };
    let trace = run_nud::<NudSpeed>(NudScript {
        events: &[(4, provisional(PEER, AA_MAC)), (40, replacement)],
        // The rejected hit has no use. Its successor misses, then a later
        // hit is superseded by a new MAC before UDP accepts the datagram.
        lookups: &[(10, PEER), (20, FAR), (30, PEER), (240, PEER)],
        uses: &[24, 44, 244],
        cycles: 500,
        ..Default::default()
    });
    assert_eq!(trace.rsp, [HIT, ND_MISS, HIT, (true, PEER_MAC, false)]);
    assert_eq!(trace.offers, [(244 + DELAY, PEER, PEER_MAC)]);
}

#[test]
fn nud_three_departures_and_full_last_interval_before_discard() {
    // Hold the accepted first probe past even the idle expiry. Neither
    // reusing the entry nor repeated S=0 NAs move the retry deadlines.
    let first = 128 * SECOND + 128;
    let second = first + 3 * RETRANS;
    let third = second + 3 * RETRANS;
    let end = third + RETRANS;
    let same = NdLearn {
        update: Bit::One,
        ..provisional(PEER, AA_MAC)
    };
    let conflict = NdLearn {
        update: Bit::One,
        override_mac: Bit::Zero,
        ..resolved(PEER, PEER_MAC)
    };
    for extra in [0, 20] {
        let mut lookups = vec![
            (16, PEER),
            (first - 20, PEER),
            (second - 20, PEER),
            (end - 2, PEER),
        ];
        if extra != 0 {
            lookups.push((end + 4, PEER));
        }
        lookups.extend([(end + extra + 1, PEER), (end + extra + 30, PEER)]);
        let trace = run_nud::<NudSpeed>(NudScript {
            events: &[
                (4, provisional(PEER, AA_MAC)),
                (first + 10, same),
                (second + 10, conflict),
                (third + 10, same),
                (end + extra + 16, resolved(PEER, PEER_MAC)),
            ],
            lookups: &lookups,
            uses: &[20, first - 16, second - 16],
            accept: &[20 + DELAY + 8, first + RETRANS + 8, second + RETRANS + 8],
            sfd: &[first, second, third],
            receiving: end - 2..end + extra,
            cycles: end + extra + 60,
            ..Default::default()
        });
        assert_eq!(
            trace.offers,
            [
                (20 + DELAY, PEER, AA_MAC),
                (first + RETRANS, PEER, AA_MAC),
                (second + RETRANS, PEER, AA_MAC),
            ]
        );
        let mut expected = vec![HIT; lookups.len() - 2];
        expected.extend([ND_MISS, (true, PEER_MAC, false)]);
        assert_eq!(trace.rsp, expected);
    }
}

#[test]
fn nud_confirmation_cancels_delay_pending_probe_and_last_timeout() {
    let sfd = [200, 260, 320];
    let end = sfd[2] + RETRANS;
    // Learn is a registered channel. The last two cases deliver its
    // confirmation on the expiry edge or on the first idle edge after it.
    for (confirm, count) in [(48, 0), (192, 1), (216, 1), (end, 3), (end + 12, 3)] {
        let positive = NdLearn {
            update: Bit::One,
            has_mac: Bit::Zero,
            router: Bit::One,
            ..resolved(PEER, 0)
        };
        let trace = run_nud::<NudSpeed>(NudScript {
            events: &[(4, provisional(PEER, AA_MAC)), (confirm - 1, positive)],
            lookups: &[(16, PEER), (confirm + 4, PEER)],
            uses: &[20, confirm + 8],
            accept: &[184, 248, 308][..count],
            sfd: &sfd[..count],
            receiving: end - 4..confirm,
            cycles: end + DELAY + 60,
            ..Default::default()
        });
        assert_eq!(trace.offers.len(), count, "confirmation at {confirm}");
        assert_eq!(trace.rsp, [HIT, (true, AA_MAC, true)]);
    }
}

#[test]
fn nud_old_sfd_cannot_charge_a_replaced_or_flushed_mapping() {
    let changed = NdLearn {
        update: Bit::One,
        from_ns: Bit::One,
        ..provisional(PEER, PEER_MAC)
    };
    for flush in [false, true] {
        let next = if flush {
            provisional(PEER, PEER_MAC)
        } else {
            changed
        };
        let trace = run_nud::<NudSpeed>(NudScript {
            events: &[(4, provisional(PEER, AA_MAC)), (210, next)],
            lookups: &[(16, PEER), (216, PEER)],
            uses: &[20, 220],
            accept: &[184],
            sfd: &[244],
            flush: if flush { &[200] } else { &[] },
            cycles: 420,
            ..Default::default()
        });
        assert_eq!(trace.rsp, [HIT, (true, PEER_MAC, false)]);
        assert_eq!(
            trace.offers,
            [(20 + DELAY, PEER, AA_MAC), (220 + DELAY, PEER, PEER_MAC)]
        );
    }
}

#[test]
fn nud_round_robin_serves_all_four_waiting_neighbors() {
    let peers: Vec<_> = (0..4).map(|k| (ip(k), AA_MAC + k as u64)).collect();
    let events: Vec<_> = peers
        .iter()
        .enumerate()
        .map(|(i, &(addr, mac))| (i * 4, provisional(addr, mac)))
        .collect();
    let mut lookups: Vec<_> = peers
        .iter()
        .enumerate()
        .map(|(i, p)| (20 + i * 8, p.0))
        .collect();
    let uses: Vec<_> = lookups.iter().map(|(t, _)| t + 4).collect();
    // Even the just-served bank becomes eligible again before the next
    // acceptance, so a fixed-priority selector would repeat the first IP.
    let accept: Vec<_> = (0..12).map(|i| 240 + 64 * i).collect();
    let sfd: Vec<_> = accept.iter().map(|t| t + 8).collect();
    let expired = sfd[11] + RETRANS + 4;
    lookups.extend(
        peers
            .iter()
            .enumerate()
            .map(|(i, p)| (expired + i * 4, p.0)),
    );
    let trace = run_nud::<NudSpeed>(NudScript {
        events: &events,
        lookups: &lookups,
        uses: &uses,
        accept: &accept,
        sfd: &sfd,
        cycles: expired + 32,
        ..Default::default()
    });
    assert_eq!(trace.accepted, peers.repeat(3));
    let mut expected: Vec<_> = peers.iter().map(|p| (true, p.1, false)).collect();
    expected.extend([ND_MISS; 4]);
    assert_eq!(trace.rsp, expected);
}
