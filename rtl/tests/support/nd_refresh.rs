// SPDX-License-Identifier: Apache-2.0
// Probe offers expose STALE at the public port. Use the entry before
// the earliest natural transition from REACHABLE, then look it up again
// with the unicast consumer stopped beyond DELAY_FIRST_PROBE_TIME.
const ND_MISS: (bool, u64, bool) = (false, 0, false);

fn peer_advertisement(flags: u8, tlla: Option<u64>) -> Vec<u8> {
    let (dst, mac) = if flags & 0x40 != 0 {
        (GUA, MAC)
    } else {
        (ALL_NODES, 0x3333_0000_0001)
    };
    let opts = tlla.map(|m| opt(2, m)).unwrap_or_default();
    eth6(mac, PEER, dst, 255, &na_msg(PEER, flags, &opts, PEER, dst))
}

#[test]
fn refresh_na_matrix_covers_router_override_and_missing_option() {
    // All four initial (R,S) pairs, eight incoming (R,S,O) triples and
    // three TLLA cases. Resolve afresh each time and never infer STALE from
    // the producer's S bit alone: we also check the cache's NUD decision.
    let mut b = Bench::default();
    let mut cases = vec![];
    for initial in [0x00, 0x40, 0x80, 0xc0] {
        for flags in (0..=0xe0).step_by(0x20) {
            for tlla in [None, Some(AA_MAC), Some(PEER_MAC)] {
                let t = b.cycles;
                b.flush.push(t);
                b.resolves.push((t + 10, PEER));
                b.frames
                    .push((t + 200, peer_advertisement(initial, Some(AA_MAC))));
                b.frames.push((t + 450, peer_advertisement(flags, tlla)));
                b.lookups.extend([(t + 700, PEER), (t + 910, PEER)]);
                b.uses.push(t + 704);
                b.cycles += 960;
                cases.push((initial, flags, tlla));
            }
        }
    }
    let o = run_with_cache::<NudSpeed>(&b);
    assert_eq!(o.sent.len(), cases.len());
    assert_eq!(o.learns.len(), cases.len());
    assert_eq!(o.updates.len(), cases.len());
    assert_eq!(o.rsp.len(), cases.len() * 2);
    let mut probes = vec![];
    for (i, (initial, flags, tlla)) in cases.into_iter().enumerate() {
        let update = o.updates[i];
        let solicited = flags & 0x40 != 0;
        let allow = flags & 0x20 != 0;
        let router = flags & 0x80 != 0;
        assert_eq!(update.ip.raw(), PEER);
        assert!(!update.from_ns.to_bool());
        assert_eq!(update.has_mac.to_bool(), tlla.is_some());
        assert_eq!(update.override_mac.to_bool(), allow);
        assert_eq!(update.stale.to_bool(), !solicited);
        assert_eq!(update.router.to_bool(), router);
        if let Some(mac) = tlla {
            assert_eq!(update.mac.raw(), mac as u128);
        }

        let (mac, role, stale) = match tlla {
            Some(PEER_MAC) if !allow => (AA_MAC, initial & 0x80 != 0, true),
            Some(PEER_MAC) => (PEER_MAC, router, !solicited),
            _ => (AA_MAC, router, !solicited && initial & 0x40 == 0),
        };
        let hit = (true, mac, role);
        if stale {
            probes.push((b.uses[i] + DELAY, PEER, mac));
        }
        assert_eq!(
            &o.rsp[2 * i..2 * i + 2],
            &[hit, hit],
            "initial={initial:x} flags={flags:x} TLLA={tlla:?}",
        );
    }
    assert_eq!(o.probes, probes);
}

#[test]
fn refresh_na_without_tlla_keeps_same_target_pending() {
    // Two resolutions of the same static gateway. A missing TLLA cannot
    // allocate a new entry or complete either command. With a live entry,
    // it can still change IsRouter while the second command is in flight.
    let b = Bench {
        resolves: vec![(0, PEER), (700, PEER)],
        frames: vec![
            (200, peer_advertisement(0xc0, None)),
            (440, peer_advertisement(0x60, Some(AA_MAC))),
            (900, peer_advertisement(0xc0, None)),
            (1200, peer_advertisement(0xe0, Some(PEER_MAC))),
        ],
        lookups: vec![(380, PEER), (650, PEER), (1120, PEER), (1410, PEER)],
        cycles: 1500,
        ..Default::default()
    };
    let o = run(&b);
    check_frames("gateway", &o.sent, &[exp_ns(PEER, GUA), exp_ns(PEER, GUA)]);
    assert_eq!(o.updates.len(), 2);
    assert!(o
        .updates
        .iter()
        .all(|l| !l.has_mac.to_bool() && l.router.to_bool()));
    assert_eq!(o.learns.len(), 2);
    assert!(o.learns[0].0 > 440 && o.learns[1].0 > 1200);
    assert_eq!(o.learn_flags, [(false, false), (false, true)]);
    assert_eq!(
        o.rsp,
        [
            ND_MISS,
            (true, AA_MAC, false),
            (true, AA_MAC, true),
            (true, PEER_MAC, true),
        ]
    );
}

#[test]
fn refresh_ns_changes_only_a_known_source_and_preserves_its_router_role() {
    // An NS with a changed SLLA updates the sender's entry. Neither an
    // identical SLLA nor an absent option should make the entry provisional.
    let mut b = Bench::default();
    let mut replies = vec![];
    let mut expected = vec![];
    let mut probes = vec![];
    for router in [false, true] {
        for slla in [None, Some(AA_MAC), Some(PEER_MAC)] {
            let t = b.cycles;
            let opts = slla.map(|m| opt(1, m)).unwrap_or_default();
            let flags = if router { 0xc0 } else { 0x40 };
            b.flush.push(t);
            b.resolves.push((t + 10, PEER));
            b.frames
                .push((t + 200, peer_advertisement(flags, Some(AA_MAC))));
            b.frames
                .push((t + 450, ns_frame(PEER, GUA, GUA, &opts, 255)));
            b.lookups.extend([(t + 700, PEER), (t + 910, PEER)]);
            b.uses.push(t + 704);
            b.cycles += 960;
            replies.push(exp_ns(PEER, GUA));
            replies.push(exp_na(GUA, PEER, slla.unwrap_or(PEER_MAC)));
            let hit = (true, slla.unwrap_or(AA_MAC), router);
            expected.extend([hit, hit]);
            if slla == Some(PEER_MAC) {
                probes.push((t + 704 + DELAY, PEER, PEER_MAC));
            }
        }
    }
    let o = run_with_cache::<NudSpeed>(&b);
    check_frames("SLLA", &o.sent, &replies);
    assert_eq!(o.learns.len(), 6);
    assert_eq!(o.updates.len(), 4);
    for (update, mac) in o.updates.iter().zip([AA_MAC, PEER_MAC, AA_MAC, PEER_MAC]) {
        assert!(update.from_ns.to_bool() && update.has_mac.to_bool());
        assert_eq!((update.ip.raw(), update.mac.raw()), (PEER, mac as u128));
    }
    assert_eq!(o.rsp, expected);
    assert_eq!(o.probes, probes);
}

#[test]
fn refresh_ignores_invalid_options_and_never_allocates_without_resolution() {
    let tlla = opt(2, PEER_MAC);
    let slla = opt(1, PEER_MAC);
    let mut bad = peer_advertisement(0x60, Some(PEER_MAC));
    bad[56] ^= 1;
    let b = Bench {
        resolves: vec![(500, PEER)],
        frames: vec![
            (0, ns_frame(PEER, sn_of(GUA), GUA, &slla, 255)),
            (200, peer_advertisement(0x60, Some(PEER_MAC))),
            (700, peer_advertisement(0xc0, Some(AA_MAC))),
            (900, bad),
            (1100, na_frame(PEER, &tlla.repeat(2), GUA)),
            (1300, ns_frame(PEER, GUA, GUA, &slla.repeat(2), 255)),
            (1500, ns_frame(PEER, GUA, GUA, &slla, 254)),
            (1700, ns_frame(0, sn_of(GUA), GUA, &[], 255)),
        ],
        lookups: vec![(400, PEER), (2000, PEER), (2020, 0)],
        cycles: 2200,
        ..Default::default()
    };
    let o = run(&b);
    check_frames(
        "known entry",
        &o.sent,
        &[exp_na(GUA, PEER, PEER_MAC), exp_ns(PEER, GUA), exp_dad_na()],
    );
    assert_eq!(o.learns.len(), 1);
    assert_eq!(o.updates.len(), 2);
    assert!(o.updates[0].from_ns.to_bool() && !o.updates[1].from_ns.to_bool());
    assert_eq!(o.rsp, [ND_MISS, (true, AA_MAC, true), ND_MISS]);
}

#[test]
fn refresh_all_banks_preserve_lookup_order_and_flush_priority() {
    // On each update edge the accepted lookup still sees the preceding
    // mapping. A refresh miss must not move the replacement pointer.
    let mut events = vec![];
    let mut lookups = vec![];
    let mut expected = vec![];
    for j in 0..4 {
        let t = 10 + j * 20;
        let ip = ip(j as u128);
        let old = resolved(ip, AA_MAC);
        let new = NdLearn {
            update: Bit::One,
            router: Bit::One,
            ..resolved(ip, PEER_MAC)
        };
        events.extend([(t, old), (t + 5, new)]);
        lookups.extend([(t + 5, ip), (t + 10, ip)]);
        expected.extend([(true, AA_MAC, false), (true, PEER_MAC, true)]);
    }
    events.push((
        90,
        NdLearn {
            update: Bit::One,
            ..resolved(ip(7), AA_MAC)
        },
    ));
    events.push((100, resolved(ip(4), AA_MAC)));
    lookups.extend((0..5).map(|j| (110 + j * 4, ip(j as u128))));
    expected.extend([
        ND_MISS,
        (true, PEER_MAC, true),
        (true, PEER_MAC, true),
        (true, PEER_MAC, true),
        (true, AA_MAC, false),
    ]);
    // Both channels register their inputs. Assert flush on the transfer edge.
    events.push((
        140,
        NdLearn {
            update: Bit::One,
            ..resolved(ip(3), AA_MAC)
        },
    ));
    lookups.push((140, ip(3)));
    expected.push((true, PEER_MAC, true));
    lookups.extend((1..=4).map(|j| (150 + j * 4, ip(j as u128))));
    expected.extend([ND_MISS; 4]);
    assert_eq!(
        cache_events::<FastAge>(&events, &lookups, &[141], 190, 0),
        expected
    );
}

#[test]
fn refresh_does_not_revive_expired_entries_or_renew_a_stale_deadline() {
    let base = NdLearn {
        router: Bit::One,
        ..resolved(PEER, AA_MAC)
    };
    let blocked = NdLearn {
        update: Bit::One,
        override_mac: Bit::Zero,
        ..resolved(PEER, PEER_MAC)
    };
    let new = NdLearn {
        override_mac: Bit::One,
        ..blocked
    };
    let resolution = NdLearn {
        update: Bit::Zero,
        ..blocked
    };
    // O=0 and a changed MAC only mark the confirmed entry stale. A second
    // attempt at lookup cannot change R or prevent idle expiry. Neither
    // another resolution of the same live target with O=0 nor an identical
    // unsolicited NA refreshes the deadline. After expiry only the resolution
    // can restore the mapping.
    let same = NdLearn {
        update: Bit::One,
        stale: Bit::One,
        ..base
    };
    let expiry = 128 * 16;
    let events = [
        (4, base),
        (20, blocked),
        (52, blocked),
        (80, resolution),
        (106, same),
        (expiry + 10, new),
        (expiry + 40, resolution),
    ];
    let lookups = [52, expiry - 10, expiry + 4, expiry + 20, expiry + 60].map(|t| (t, PEER));
    let old = (true, AA_MAC, true);
    assert_eq!(
        cache_events::<FastAge>(&events, &lookups, &[], expiry + 80, 0),
        [old, old, ND_MISS, ND_MISS, (true, PEER_MAC, false)]
    );

    // Just before natural expiry, O=0 cannot reset the original 128-tick
    // age. A solicited confirmation without TLLA, however, renews it.
    let confirm = NdLearn {
        update: Bit::One,
        has_mac: Bit::Zero,
        ..base
    };
    for (event, after) in [(blocked, ND_MISS), (same, ND_MISS), (confirm, old)] {
        let events = [(4, base), (expiry - 40, event)];
        let lookups = [(expiry - 20, PEER), (expiry + 12, PEER)];
        assert_eq!(
            cache_events::<FastAge>(&events, &lookups, &[], expiry + 40, 0),
            [old, after]
        );
    }
}
