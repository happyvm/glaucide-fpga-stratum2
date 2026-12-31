// SPDX-License-Identifier: Apache-2.0
const OUTCOMES_PER_POLL: u16 = 4;
const OUTCOME_SEQUENCE_COUNT: u16 = OUTCOMES_PER_POLL.pow(4);

fn check_poll_sequences<const TAGGED: bool>(v6: bool, base: u8) {
    for case in 0..OUTCOME_SEQUENCE_COUNT {
        let start = 0u64.wrapping_sub(4 * SEC);
        let mut b = bench_profile::<TAGGED>();
        let peer = if v6 { PEER6 } else { PEER4 as u128 };
        b.set_ntp(start);
        b.poll.set(U::from(base));
        b.slot(0, peer, v6, true);
        b.until_reqs(1, 300);
        let mut exponent = base;
        let mut regular = false;
        let mut samples = 0;
        let mut misses = 0;
        for i in 0..4 {
            let q = b.reqs[i].clone();
            let t1 = b.ntp();
            assert_eq!(q.t1(), t1.max(1));
            if TAGGED {
                b.confirm(q.t1(), t1);
            }
            let outcome = case >> (2 * i) & 3;
            match outcome {
                0 => {
                    b.feed(rfc_time_reply(&q, t1));
                    samples += 1;
                }
                1 => {}
                2 => b.feed(kod_reply(&q, peer, b"INIT")),
                3 => {
                    b.feed(kod_reply(&q, peer, b"RATE"));
                    misses += 1;
                    exponent = (exponent + 1).min(10);
                    regular = true;
                }
                _ => unreachable!(),
            }
            assert_eq!(b.samples_got.len(), samples, "pattern {case:08b}, poll {i}");
            assert_eq!(b.misses.len(), misses, "pattern {case:08b}, poll {i}");
            let interval = if regular || i == 3 {
                SEC << exponent
            } else {
                2 * SEC
            };
            // INIT and silence both leave the poll open. Their only miss
            // occurs at the deadline, even when RATE has delayed the retry.
            if matches!(outcome, 1 | 2) {
                let deadline = u64::from(DEADLINE_S) * SEC;
                b.advance(deadline - POLL_TICK, 1, 300);
                assert_eq!(b.reqs.len(), i + 1);
                assert_eq!(b.misses.len(), misses, "early miss, pattern {case:08b}, poll {i}");
                b.advance(POLL_TICK, 1, 300);
                misses += 1;
                assert_eq!(b.misses.len(), misses, "deadline, pattern {case:08b}, poll {i}");
                if interval > deadline {
                    assert_eq!(b.reqs.len(), i + 1);
                    expect_next_poll(&mut b, interval - deadline);
                }
                assert_eq!(b.reqs.len(), i + 2);
            } else {
                expect_next_poll(&mut b, interval);
            }
            assert_eq!(
                b.misses.len(),
                misses,
                "timeout count, pattern {case:08b}, poll {i}"
            );
        }
    }
}

#[test]
fn rfc5905_s13_2_every_four_poll_outcome_sequence_paces_legacy_peers() {
    for v6 in [false, true] {
        check_poll_sequences::<false>(v6, 4);
    }
}

#[test]
fn rfc5905_s13_2_every_four_poll_outcome_sequence_paces_native_peers() {
    for v6 in [false, true] {
        check_poll_sequences::<false>(v6, 6);
        check_poll_sequences::<true>(v6, 6);
    }
}

#[test]
fn rfc8633_s5_4_every_four_poll_outcome_sequence_caps_confirmed_rate_backoff() {
    for v6 in [false, true] {
        check_poll_sequences::<true>(v6, 9);
    }
}

fn check_reopen_after_kiss<const TAGGED: bool>(
    v6: bool,
    code: &[u8; 4],
    phase: usize,
) {
    let mut b = bench_profile::<TAGGED>();
    let peer = if v6 { PEER6 } else { PEER4 as u128 };
    b.rnd_seq = true;
    b.slot(0, peer, v6, true);
    b.until_reqs(1, 300);
    let initial = b.reqs[0].clone();
    if TAGGED {
        b.confirm(initial.t1(), T0);
    }
    let kiss = kod_reply(&initial, peer, code);
    b.feed(kiss.clone());
    assert_eq!(b.misses.len(), 1);
    b.run(phase);
    b.slot(0, peer, v6, false);
    b.run(40);
    b.advance(1, 1, 80);
    b.slot(0, peer, v6, true);
    b.until_reqs(2, 300);
    let current = b.reqs[1].clone();
    assert_ne!(current.t1(), initial.t1());
    if TAGGED {
        b.confirm(initial.t1(), T0);
        b.confirm(current.t1(), b.ntp());
    }
    b.feed(kiss);
    assert_eq!(b.misses.len(), 1);
    b.feed(rfc_time_reply(&current, b.ntp()));
    assert_eq!(b.samples_got.len(), 1);
    expect_next_poll(&mut b, 2 * SEC);
}

#[test]
fn rfc5905_s7_4_disabled_association_forgets_rate_deny_and_restrict() {
    for v6 in [false, true] {
        for code in [b"RATE", b"DENY", b"RSTR"] {
            for phase in 0..8 {
                check_reopen_after_kiss::<false>(v6, code, phase);
                check_reopen_after_kiss::<true>(v6, code, phase);
            }
        }
    }
}
