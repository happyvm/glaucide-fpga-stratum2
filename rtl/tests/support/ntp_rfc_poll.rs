// SPDX-License-Identifier: Apache-2.0
// RFC 5905 §§13.1–13.2. The poll clock has 64 ticks/s. Drive its edges
// explicitly so that CPU simulation speed and serialization cannot hide
// an interval accidentally measured from an earlier scheduling decision.
const POLL_TICK: u64 = SEC / 64;

fn expect_next_poll(b: &mut Bench<impl Future<Output = ()>>, interval: u64) {
    let count = b.reqs.len();
    b.advance(interval - POLL_TICK, 1, 300);
    assert_eq!(b.reqs.len(), count, "poll before interval elapsed");
    b.advance(POLL_TICK, 1, 300);
    assert_eq!(b.reqs.len(), count + 1, "poll missing at interval");
}

fn check_resolution_spacing<const TAGGED: bool>() {
    for v6 in [false, true] {
        let mut b = bench_profile::<TAGGED>();
        b.set_ntp(0u64.wrapping_sub(POLL_TICK));
        b.all_found = false;
        b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
        b.run(200);
        assert!(b.reqs.is_empty());
        b.all_found = true;
        b.advance(2 * POLL_TICK, 1, 300);
        let q = b.reqs[0].clone();
        assert_eq!(q.t1(), POLL_TICK);
        if TAGGED {
            b.confirm(q.t1(), POLL_TICK);
        }
        b.feed(rfc_time_reply(&q, POLL_TICK));
        assert_eq!(b.samples_got.len(), 1);
        expect_next_poll(&mut b, 2 * SEC);
        assert!(b.misses.is_empty());
    }
}

#[test]
fn rfc5905_s13_1_resolution_never_shortens_iburst() {
    check_resolution_spacing::<false>();
    check_resolution_spacing::<true>();
}

fn check_regular_spacing<const TAGGED: bool>(poll: u8, v6: bool) {
    let mut b = bench_profile::<TAGGED>();
    // Cross the 32-bit tick counter wrap even with the shortest period.
    let start = (1u64 << 58) - 10 * SEC;
    b.set_ntp(start);
    b.poll.set(U::from(poll));
    b.slot(0, if v6 { PEER6 } else { PEER4 as u128 }, v6, true);
    for i in 0..4 {
        b.set_ntp(start + 2 * SEC * i as u64);
        if i == 3 {
            b.hold_pay = true;
            b.run(200);
            assert!(b.open.iter().any(|q| !q.is_empty()));
            b.set_ntp(b.ntp() + SEC / 4);
            b.hold_pay = false;
        }
        b.until_reqs(i + 1, 300);
        let q = b.reqs[i].clone();
        assert_eq!(q.t1(), b.ntp());
        if TAGGED {
            b.confirm(q.t1(), b.ntp());
        }
        b.feed(rfc_time_reply(&q, b.ntp()));
    }
    assert_eq!(b.samples_got.len(), 4);
    expect_next_poll(&mut b, SEC << poll.clamp(4, 17));
    assert!(b.misses.is_empty());
}

#[test]
fn rfc5905_s13_2_stalled_fourth_transmission_keeps_full_regular_interval() {
    for poll in (4..=17).chain([0, 255]) {
        for v6 in [false, true] {
            check_regular_spacing::<false>(poll, v6);
            check_regular_spacing::<false>(poll, v6);
            check_regular_spacing::<true>(poll, v6);
        }
    }
}

#[test]
fn rfc8633_s5_4_rate_after_delayed_tx_uses_actual_sfd() {
    for (peer, v6) in [(PEER4 as u128, false), (PEER6, true)] {
        for start in [T0 + 3 * SEC / 4, 0u64.wrapping_sub(SEC / 4)] {
            let mut b = bench_profile::<true>();
            b.set_ntp(start);
            b.poll.set(U::from(4u8));
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            let actual = start.wrapping_add(SEC / 2);
            b.set_ntp(actual);
            b.confirm(q.t1(), actual);
            let mut rate = kod_reply(&q, peer, b"RATE");
            rate.rx_ts = actual + SEC / 1000;
            b.feed(rate);
            assert_eq!(b.misses.len(), 1);
            expect_next_poll(&mut b, 32 * SEC);
            assert_eq!(b.misses.len(), 1);
        }
    }
}

#[test]
fn rfc5905_s13_1_deadline_uses_confirmed_second_across_wrap() {
    let mut b = bench_profile::<true>();
    b.set_ntp(0u64.wrapping_sub(SEC / 4));
    b.slot(0, PEER6, true, true);
    b.until_reqs(1, 300);
    b.set_ntp(SEC / 4);
    b.confirm(b.reqs[0].t1(), SEC / 4);
    // The local whole-second timeout expires at 2.0, the poll at 2.25.
    b.set_ntp(2 * SEC - 1);
    b.run(300);
    assert!(b.misses.is_empty());
    b.set_ntp(2 * SEC);
    b.run(300);
    assert_eq!((b.misses.len(), b.reqs.len()), (1, 1));
    b.advance(SEC / 4, 1, 300);
    assert_eq!((b.misses.len(), b.reqs.len()), (1, 2));
}

#[test]
fn rfc5905_s13_1_reordered_confirmations_keep_independent_poll_times() {
    let mut b = bench_profile::<true>();
    b.rnd_seq = true;
    b.slot(0, PEER4 as u128, false, true);
    b.slot(1, PEER6, true, true);
    b.wait_reqs(2);
    b.set_ntp(T0 + SEC);
    for (i, t1) in [(1, T0 + SEC / 2), (0, T0 + 3 * SEC / 4)] {
        let q = b.reqs[i].clone();
        b.confirm(q.t1(), t1);
        b.feed(rfc_time_reply(&q, t1));
    }
    assert_eq!(b.samples_got.len(), 2);
    expect_next_poll(&mut b, SEC + SEC / 2);
    assert_eq!(b.reqs[2].dst_ip, PEER6);
    expect_next_poll(&mut b, SEC / 4);
    assert_eq!(b.reqs[3].dst_ip, PEER4 as u128);
}

// The deadline is a local policy. An RX frame can win arbitration over
// SCAN on the first cycle of the expired second, before it closes f_out.
fn check_expired_at_rx<const TAGGED: bool>(deny: bool) {
    for phase in 0..12 {
        let mut b = bench_profile::<TAGGED>();
        let t1 = T0 + SEC / 2;
        b.set_ntp(t1);
        b.slot(0, PEER6, true, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        if TAGGED {
            b.confirm(q.t1(), t1);
        }
        let mut r = if deny {
            kod_reply(&q, PEER6, b"DENY")
        } else {
            rfc_time_reply(&q, t1)
        };
        r.rx_ts = T0 + 2 * SEC;
        b.run(phase);
        b.set_ntp(r.rx_ts);
        b.feed(r);
        b.run(100);
        assert!(b.samples_got.is_empty(), "late sample at phase {phase}");
        assert_eq!(b.misses.len(), 1);
        b.advance(SEC / 2, 1, 300);
        assert_eq!(b.reqs.len(), 2, "late KoD at phase {phase}");
    }
}

#[test]
fn rfc5905_s8_expired_reply_cannot_win_against_timeout_scan() {
    check_expired_at_rx::<false>(false);
    check_expired_at_rx::<true>(false);
}

#[test]
fn rfc8633_s5_4_expired_deny_cannot_win_against_timeout_scan() {
    check_expired_at_rx::<false>(true);
    check_expired_at_rx::<true>(true);
}

#[test]
fn rfc5905_s13_1_missing_confirmation_cannot_reuse_previous_sfd() {
    for v6 in [false, true] {
        let (mut b, first, _) = rfc_poll(v6);
        b.feed(rfc_time_reply(&first, T0));
        b.advance(2 * SEC, 1, 300);
        let second = b.reqs[1].clone();
        b.run(300);
        assert!(b.misses.is_empty());
        b.advance(2 * SEC, 1, 300);
        assert_eq!((b.misses.len(), b.reqs.len()), (0, 2));
        b.tx_window();
        assert_eq!((b.misses.len(), b.reqs.len()), (0, 2));
        b.tx_window();
        assert_eq!((b.misses.len(), b.reqs.len()), (1, 2));
        b.advance(2 * SEC - SEC / 64, 1, 300);
        assert_eq!(b.reqs.len(), 2);
        b.advance(SEC / 64, 1, 300);
        assert_eq!((b.misses.len(), b.reqs.len()), (1, 3));
        let third = b.reqs[2].clone();
        // A stale completion cannot validate the new response.
        b.confirm(second.t1(), T0 + 2 * SEC);
        b.feed(rfc_time_reply(&third, T0 + 6 * SEC));
        assert_eq!(b.samples_got.len(), 1);
        b.confirm(third.t1(), T0 + 6 * SEC);
        b.feed(rfc_time_reply(&third, T0 + 6 * SEC));
        assert_eq!(b.samples_got.len(), 2);
        assert_eq!(b.misses.len(), 1);
    }
}

#[test]
fn rfc5905_s13_1_reconfigured_slot_requires_a_new_tx_confirmation() {
    for (old_v6, old_addr) in [(false, PEER4 as u128), (true, PEER6)] {
        for (new_v6, new_addr) in [(false, PEER4 as u128), (true, PEER6)] {
            let mut b = bench_profile::<true>();
            b.slot(0, old_addr, old_v6, true);
            b.until_reqs(1, 300);
            let old = b.reqs[0].clone();
            b.slot(0, old_addr, old_v6, false);
            b.run(300);

            let now = T0 + SEC / 2;
            b.set_ntp(now);
            b.slot(0, new_addr, new_v6, true);
            b.until_reqs(2, 300);
            let new = b.reqs[1].clone();
            assert_ne!(old.t1(), new.t1());
            assert_eq!((new.v6, new.dst_ip), (new_v6, new_addr));

            let reply = rfc_time_reply(&new, now);
            b.confirm(old.t1(), T0);
            b.feed(reply.clone());
            assert!(b.samples_got.is_empty() && b.misses.is_empty());

            b.confirm(new.t1(), now);
            b.feed(kod_reply(&old, old_addr, b"DENY"));
            b.feed(rfc_time_reply(&old, T0));
            assert!(b.samples_got.is_empty() && b.misses.is_empty());
            b.feed(reply.clone());
            assert_eq!(b.samples_got.len(), 1);
            check_good(&b.samples_got[0].0, &with_t1(&new, now), &reply, 0);
        }
    }
}

#[test]
fn rfc5905_s13_2_failed_resolution_counts_once_and_paces_next_attempt() {
    for v6 in [false, true] {
        let (mut b, q, _) = rfc_poll(v6);
        b.feed(rfc_time_reply(&q, T0));
        b.all_found = false;
        let before = b.lookups.len();
        b.advance(2 * SEC, 1, 300);
        b.advance(SEC / 2, 32, 80);
        assert_eq!(b.lookups.len() - before, RES_TRIES as usize);
        assert_eq!(b.resolves.len(), 1);
        if v6 {
            assert!(b.misses.is_empty());
            b.advance(4 * SEC, 1, 300);
            b.finish_nd(false);
            assert_eq!(b.nd_errors, [1]);
        }
        assert_eq!((b.misses.len(), b.reqs.len()), (1, 1));
        b.all_found = true;
        expect_next_poll(&mut b, if v6 { 2 * SEC } else { SEC + SEC / 2 });
        assert_eq!(b.misses.len(), 1);
    }
}

#[test]
fn rfc5905_s13_1_confirmation_during_timeout_scan_replaces_provisional_deadline() {
    for phase in 0..12 {
        let mut b = bench_profile::<true>();
        b.slot(0, PEER4 as u128, false, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        b.run(phase);
        b.set_ntp(T0 + 2 * SEC);
        let sfd = b.ntp() - SEC / 4;
        b.confirm(q.t1(), sfd);
        b.run(80);
        assert!(b.misses.is_empty(), "phase {phase}");
        let mut r = rfc_time_reply(&q, sfd);
        r.rx_ts = b.ntp();
        b.feed(r);
        assert_eq!(b.samples_got.len(), 1);
        expect_next_poll(&mut b, 2 * SEC - SEC / 4);
    }
}

fn check_rx_before_deadline<const TAGGED: bool>() {
    let mut b = bench_profile::<TAGGED>();
    let t1 = 0u64.wrapping_sub(SEC / 4);
    b.set_ntp(t1);
    b.slot(0, PEER4 as u128, false, true);
    b.until_reqs(1, 300);
    let q = b.reqs[0].clone();
    if TAGGED {
        b.confirm(q.t1(), t1);
    }
    let mut r = rfc_time_reply(&q, t1);
    r.rx_ts = SEC - 1;
    b.set_ntp(r.rx_ts);
    b.reply(r);
    b.run(9);
    assert!(matches!(b.inq.front(), Some((true, _, _))));
    b.set_ntp(SEC);
    b.run(200);
    assert_eq!(b.samples_got.len(), 1);
    assert!(b.misses.is_empty());
}

#[test]
fn rfc5905_s8_arrival_before_deadline_survives_parsing_across_era_timeout() {
    check_rx_before_deadline::<false>();
    check_rx_before_deadline::<true>();
}

#[test]
fn rfc5905_s13_1_all_sfd_fractions_use_the_correct_scheduler_tick() {
    for phase in 0..64 {
        let mut b = bench_profile::<true>();
        b.slot(0, PEER4 as u128, false, true);
        b.until_reqs(1, 300);
        let q = b.reqs[0].clone();
        let tick = T0 + phase * POLL_TICK;
        // Last 32.32 unit of each 1/64 s bin. The 26 low bits of T1
        // matter to the sample, but not to the scheduler's tick number.
        let sfd = tick + POLL_TICK - 1;
        b.set_ntp(sfd);
        b.confirm(q.t1(), sfd);
        b.feed(rfc_time_reply(&q, sfd));
        assert_eq!(b.samples_got.len(), 1);
        b.set_ntp(tick + 2 * SEC - 1);
        b.run(150);
        assert_eq!(b.reqs.len(), 1, "early at tick {phase}");
        b.advance(1, 1, 150);
        assert_eq!(b.reqs.len(), 2, "late at tick {phase}");
    }
}

#[test]
fn rfc8633_s5_4_rate_either_side_of_era_expiry_uses_arrival_time() {
    for v6 in [false, true] {
        for expired in [false, true] {
            let mut b = bench_profile::<true>();
            let t1 = 0u64.wrapping_sub(SEC + SEC / 2);
            b.set_ntp(t1);
            b.poll.set(U::from(4u8));
            let peer = if v6 { PEER6 } else { PEER4 as u128 };
            b.slot(0, peer, v6, true);
            b.until_reqs(1, 300);
            let q = b.reqs[0].clone();
            b.confirm(q.t1(), t1);
            let mut rate = kod_reply(&q, peer, b"RATE");
            rate.rx_ts = if expired { 0 } else { u64::MAX };
            b.set_ntp(rate.rx_ts);
            b.reply(rate);
            b.run(9);
            // Both packets finish parsing in the new era.
            b.set_ntp(0);
            b.run(150);
            assert_eq!(b.misses.len(), 1);
            assert!(b.samples_got.is_empty());
            let interval = if expired { 2 * SEC } else { 32 * SEC };
            expect_next_poll(&mut b, t1.wrapping_add(interval));
            assert_eq!(b.misses.len(), 1);
        }
    }
}

#[test]
fn rfc5905_s13_1_step_after_a_confirmed_sample_discards_the_old_time_base() {
    for new_time in [T0 - 100 * SEC, T0 + 100 * SEC] {
        let (mut b, q, _) = rfc_poll(false);
        b.feed(rfc_time_reply(&q, T0));
        assert_eq!(b.samples_got.len(), 1);
        b.set_ntp(new_time);
        b.now |= 1;
        b.run(200);
        assert_eq!(b.reqs.len(), 1);
        expect_next_poll(&mut b, 2 * SEC);
        assert!(b.misses.is_empty());
    }
}
