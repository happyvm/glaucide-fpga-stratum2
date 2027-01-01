// SPDX-License-Identifier: Apache-2.0
// Observe the scheduler on the client side of the UDP interface. A queued
// frame downstream of this interface cannot be cancelled by an incoming KoD.
fn check_passive_kisses<C: ConfigSet>() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_config::<true, C>();
        b.poll.set(U::from(4u8));
        b.rnd.set(U::from(0x1357_9bdfu64));
        b.slot(0, peer, v6, true);
        let q = x_kod_request::<C>(&mut b, 1, T0);
        // Include close spellings, empty and binary identifiers. A code
        // alone cannot select an action outside stratum zero either.
        let codes = [
            b"INIT", b"STEP", b"ZZZZ", b"XENY", b"rate", b"DEN\0", b"RST ", &[0; 4], &[255; 4],
        ];
        for attempt in 0..2 {
            let at = T0 + attempt * 2 * SEC;
            let poll = b.reqs[attempt as usize].clone();
            b.confirm(poll.t1(), at);
            for code in codes {
                let mut kiss = kod_reply(&poll, peer, code);
                kiss.rx_ts = at + SEC / 1000;
                kiss.pay[32..48].fill(0);
                x_kod_feed::<C>(&mut b, kiss, false);
                assert!(
                    b.misses.is_empty() && b.withdrawals.is_empty(),
                    "consumed {code:?}"
                );
                assert_eq!(b.samples_got.len(), attempt as usize);
            }
            if attempt == 0 {
                let mut good = rfc_time_reply(&q, T0);
                good.pay[12..16].copy_from_slice(b"RATE");
                x_kod_feed::<C>(&mut b, good, false);
                assert_eq!(b.samples_got.len(), 1);
            }
            b.set_ntp(at + 2 * SEC - 1);
            b.run(300);
            assert!(b.misses.is_empty());
            x_kod_request::<C>(&mut b, attempt as usize + 2, at + 2 * SEC);
        }
        assert_eq!(b.misses.len(), 1);
        assert!(b.withdrawals.is_empty());
    }
}

#[test]
fn passive_kisses_leave_the_poll_open_until_a_reply_or_the_original_deadline() {
    check_passive_kisses::<Board>();
    check_passive_kisses::<SignedKodPeer<false>>();
}

#[test]
fn passive_kisses_leave_interleaved_polls_and_misses_unchanged() {
    check_passive_kisses::<InterleavedPeer>();
    check_passive_kisses::<SignedKodPeer<true>>();
}

// Ticks in all exact boundary checks are aligned to the 1/64 s scheduler.
fn one_group_grant(b: &mut Bench<impl Future<Output = ()>>, seconds: u64, slot: u16) -> ReqOut {
    let count = b.reqs.len();
    let lookups = b.lookups.len();
    b.advance(seconds * SEC - 1, 1, 400);
    assert_eq!(b.reqs.len(), count, "early departure for slot {slot}");
    assert_eq!(b.lookups.len(), lookups, "early lookup for slot {slot}");
    b.advance(1, 1, 600);
    assert_eq!(
        b.reqs.len(),
        count + 1,
        "wrong admission count for slot {slot}"
    );
    assert_eq!(b.lookups.len(), lookups + 1);
    let next = b.reqs[count].clone();
    assert_eq!(next.sport & 3, slot);
    next
}

fn check_rate_rotation<C: ConfigSet>(v6: bool, limited: usize) {
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    let mut b = bench_config::<true, C>();
    // Exercise wrap of both the NTP seconds and 32-bit scheduler tick.
    b.set_ntp(0u64.wrapping_sub(15 * SEC));
    b.poll.set(U::from(4u8));
    for i in 0..4 {
        b.slot(i, peer, v6, true);
    }
    b.wait_reqs(4);
    let polls = b.reqs.clone();
    for (i, q) in polls.iter().enumerate() {
        assert_eq!(q.sport & 3, i as u16);
        b.confirm(q.t1(), q.t1());
    }
    let mut rate = kod_reply(&polls[limited], peer, b"RATE");
    rate.pay[2] = 127;
    if C::UPSTREAM_CMAC[limited].0 != 0 {
        feed_kod_slot::<C>(&mut b, limited, rate.clone(), true);
        assert!(b.misses.is_empty());
    }
    b.hold_miss = true;
    feed_kod_slot::<C>(&mut b, limited, rate.clone(), false);
    b.run(180);
    b.hold_miss = false;
    b.run(120);
    feed_kod_slot::<C>(&mut b, limited, rate, false);
    for (i, q) in polls.iter().enumerate() {
        if i != limited {
            feed_kod_slot::<C>(&mut b, i, rfc_time_reply(q, q.t1()), false);
        }
    }
    assert_eq!(b.misses.len(), 1);
    assert_eq!(b.misses[0].0, limited as u8);
    assert_eq!(b.samples_got.len(), 3);
    for step in 1..=5 {
        let slot = (limited + step) % 4;
        let q = one_group_grant(&mut b, 32, slot as u16);
        assert_eq!(q.bytes[2], 5);
        // Confirmation arrives two ticks after the actual SFD. Guard
        // starts again at receipt, preserving the real T1 for the sample.
        b.advance(SEC / 32, 1, 100);
        b.confirm(q.t1(), q.t1());
        feed_kod_slot::<C>(&mut b, slot, rfc_time_reply(&q, q.t1()), false);
        assert_eq!(b.samples_got.len(), 3 + step);
        assert_eq!(b.samples_got.last().unwrap().0.peer.raw(), slot as u128);
    }
    assert_eq!(b.misses.len(), 1);
    assert!(b.withdrawals.is_empty());
}

#[test]
fn shared_rate_rotates_all_four_associations_across_era_and_confirmation_delay() {
    for v6 in [false, true] {
        for limited in 0..4 {
            check_rate_rotation::<BoardFrance>(v6, limited);
        }
    }
}

#[test]
fn shared_rate_covers_signed_and_mixed_peers_but_rejects_bad_tags() {
    for v6 in [false, true] {
        check_rate_rotation::<SignedKodPeer<false, true>>(v6, 2);
        check_rate_rotation::<SignedKodPeer<false, true, true>>(v6, 1);
    }
}

#[test]
fn single_rate_waits_for_updated_poll_after_miss_backpressure() {
    let peer = PEER4 as u128;
    // Visit both SCAN stages for each of the four possible pointers.
    for phase in 0..8 {
        let mut b = bench_config::<true, BoardFrance>();
        b.poll.set(U::from(4u8));
        b.slot(0, peer, false, true);
        b.hold_miss = true;
        b.until_reqs(1, 300);
        // Fill the two-place channel. The third RATE is accepted by RX
        // on time, but the client cannot commit its PollMiss yet.
        for seconds in [32, 64] {
            let q = b.reqs.last().unwrap().clone();
            b.confirm(q.t1(), b.ntp());
            b.feed(kod_reply(&q, peer, b"RATE"));
            b.advance(seconds * SEC, 1, 400);
        }
        assert_eq!(b.reqs.len(), 3);
        let q = b.reqs[2].clone();
        assert_eq!(q.bytes[2], 6);
        b.confirm(q.t1(), b.ntp());
        b.run(phase);
        b.feed(kod_reply(&q, peer, b"RATE"));
        b.advance(64 * SEC, 1, 300);
        assert_eq!(b.reqs.len(), 3);
        // Release at the old deadline. The new deadline is 128 s from T1.
        b.hold_miss = false;
        b.run(300);
        assert_eq!(b.misses.len(), 3);
        assert_eq!(b.lookups.len(), 3, "early lookup at phase {phase}");
        assert_eq!(b.reqs.len(), 3, "early poll at phase {phase}");
        assert_eq!(one_group_grant(&mut b, 64, 0).bytes[2], 7);
    }
}

#[test]
fn shared_rate_counts_distinct_pending_polls_once_and_saturates() {
    for base in [4u8, 9, 10, 12] {
        let mut b = bench_config::<true, BoardFrance>();
        b.poll.set(U::from(base));
        for i in [1, 3] {
            b.slot(i, PEER6, true, true);
        }
        b.wait_reqs(2);
        let polls = b.reqs.clone();
        for q in &polls {
            b.confirm(q.t1(), q.t1());
        }
        for (i, q) in polls.iter().enumerate() {
            let rate = kod_reply(q, PEER6, b"RATE");
            b.feed(rate.clone());
            b.feed(rate);
            assert_eq!(b.misses.len(), i + 1);
        }
        let expected = (base + 2).min(10).max(base);
        let q = one_group_grant(&mut b, 1 << expected, 1);
        assert_eq!(q.bytes[2], expected);
        b.confirm(q.t1(), q.t1());
        b.feed(kod_reply(&q, PEER6, b"RATE"));
        let next = (expected + 1).min(10).max(base);
        assert_eq!(one_group_grant(&mut b, 1 << next, 3).bytes[2], next);
        assert_eq!(b.misses.len(), 3);
    }
}

#[test]
fn shared_rate_fixed_port_matches_the_only_remaining_poll_after_rotation() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_profile::<true>();
        b.poll.set(U::from(4u8));
        b.slot(0, peer, v6, true);
        b.slot(2, peer, v6, true);
        b.wait_reqs(2);
        let polls = b.reqs.clone();
        assert_eq!(polls[0].sport, polls[1].sport);
        for q in &polls {
            b.confirm(q.t1(), q.t1());
        }
        b.feed(kod_reply(&polls[0], peer, b"RATE"));
        b.feed(rfc_time_reply(&polls[1], polls[1].t1()));
        assert_eq!(b.samples_got.len(), 1);
        assert_eq!(b.samples_got[0].0.peer.raw(), 2);
        b.advance(32 * SEC, 1, 500);
        assert_eq!(b.reqs.len(), 3);
        let q = b.reqs[2].clone();
        b.confirm(q.t1(), q.t1());
        b.feed(kod_reply(&q, peer, b"RATE"));
        assert_eq!(b.misses.iter().map(|m| m.0).collect::<Vec<_>>(), [0, 2]);
        b.advance(64 * SEC - 1, 1, 600);
        assert_eq!(b.reqs.len(), 3);
        b.advance(1, 1, 600);
        assert_eq!(b.reqs.len(), 4);
        assert_eq!(b.reqs[3].bytes[2], 6);
    }
}

#[test]
fn shared_rate_stops_pending_resolution_then_yields_after_last_failure() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        let mut b = bench_config::<true, BoardFrance>();
        b.poll.set(U::from(4u8));
        b.slot(0, peer, v6, true);
        b.slot(1, peer, v6, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        b.confirm(q.t1(), T0);
        b.all_found = false;
        b.learn = false;
        b.advance(SEC / 4, 1, 200);
        assert_eq!(b.resolves.len(), 1);
        b.feed(kod_reply(&q, peer, b"RATE"));
        assert_eq!(b.misses.len(), 1);
        b.advance(32 * SEC - 1, 1, 400);
        assert_eq!(b.lookups.len(), 2);
        b.advance(1, 1, 200);
        assert_eq!(b.lookups.len(), 3);
        for _ in 2..RES_TRIES {
            b.advance(SEC / 32, 1, 200);
        }
        assert_eq!(b.lookups.len(), 1 + RES_TRIES as usize);
        // Advancing NTP time alone does not reopen the neighbour guard.
        assert_eq!(b.resolves.len(), 1);
        if v6 {
            // Only the alias whose RATE window has reopened is waiting.
            // Its eighth cache miss cannot hand off the turn by itself.
            b.advance(SEC, 1, 200);
            assert_eq!(b.lookups.len(), 1 + RES_TRIES as usize);
            assert!(b.nd_errors.is_empty());
            b.finish_nd(false);
            assert_eq!(b.nd_errors, [2]);
        }
        b.all_found = true;
        let next = one_group_grant(&mut b, 32, 0);
        assert_eq!(next.bytes[2], 5);
        // No regular miss for an alias that has never transmitted.
        assert_eq!(b.misses.len(), 1);
    }
}

#[test]
fn shared_rate_lost_confirmation_and_step_preserve_spacing() {
    let mut b = bench_config::<true, BoardFrance>();
    b.poll.set(U::from(4u8));
    b.slot(0, PEER6, true, true);
    b.slot(2, PEER6, true, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    b.confirm(q.t1(), T0);
    b.feed(kod_reply(&q, PEER6, b"RATE"));
    let lost = one_group_grant(&mut b, 32, 2);
    b.advance(2 * SEC, 1, 300);
    b.tx_window();
    assert_eq!((b.misses.len(), b.reqs.len()), (1, 2));
    b.tx_window();
    assert_eq!(b.misses.len(), 2);
    b.confirm(lost.t1(), b.ntp());
    let q = one_group_grant(&mut b, 32, 0);
    b.confirm(q.t1(), b.ntp());
    b.feed(kod_reply(&q, PEER6, b"RATE"));
    b.advance(63 * SEC, 1, 300);
    assert_eq!(b.reqs.len(), 3);
    b.set_ntp(T0 - 20 * SEC);
    b.now |= 4;
    b.run(300);
    assert_eq!(b.reqs.len(), 3);
    assert_eq!(one_group_grant(&mut b, 64, 2).bytes[2], 6);
}

#[test]
fn shared_rate_keeps_two_servers_independent_across_a_partial_disable() {
    let mut b = bench_config::<true, BoardFrance>();
    b.poll.set(U::from(4u8));
    // Same low bits, different families.
    let peer4 = PEER4 as u128;
    let peer6 = (PEER6 & !0xffff_ffff) | peer4;
    for i in [0, 2] {
        b.slot(i, peer4, false, true);
        b.slot(i + 1, peer6, true, true);
    }
    b.wait_reqs(4);
    let polls = b.reqs.clone();
    for q in &polls {
        b.confirm(q.t1(), q.t1());
    }
    for (i, q) in polls.iter().enumerate() {
        if i == 2 {
            b.feed(rfc_time_reply(q, q.t1()));
        } else {
            b.feed(kod_reply(q, q.dst_ip, b"RATE"));
        }
    }
    assert_eq!(b.samples_got.len(), 1);
    assert_eq!(b.misses.len(), 3);
    b.slot(2, peer4, false, false);
    b.run(200);
    let first = one_group_grant(&mut b, 32, 0);
    assert_eq!(first.bytes[2], 5);
    b.advance(SEC / 4, 1, 150);
    b.confirm(first.t1(), first.t1());
    b.feed(rfc_time_reply(&first, first.t1()));
    // The confirmation for slot 0 must not refresh the IPv6 group.
    b.advance(32 * SEC - SEC / 4, 1, 400);
    assert_eq!(b.reqs.len(), 6);
    assert_eq!(b.reqs[5].sport & 3, 1);
    assert_eq!(b.reqs[5].bytes[2], 6);
    b.advance(SEC / 4, 1, 400);
    assert_eq!(b.reqs.len(), 7);
    assert_eq!(b.reqs[6].sport & 3, 0);
}
