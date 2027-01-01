// SPDX-License-Identifier: Apache-2.0
// RFC 5905 §11.3 / Appendix A.5.5.6. Use the board's tagged, deduplicated
// path. PI gains, holdover duration and slew-only recovery are local policy.
use super::{
    bench_profile, sel, signed32, Bench, Obs, Selected, FREQ, MAXTRIM, PANIC, Q32, SETTLE, SPIK,
    SYNC, U,
};
use std::future::Future;

fn observe(
    b: &mut Bench<impl Future<Output = ()>>,
    now: u64,
    stamp: u64,
    offset: i64,
    poll: u8,
) -> Obs {
    let update = Selected {
        t4: U::from(stamp),
        ..sel(true, offset as u64, 0)
    };
    let trace = b.event(update, now, poll, SETTLE);
    for o in &trace {
        assert!(!o.step_en, "unexpected clock step");
        assert!(signed32(o.trim).abs() <= i64::from(MAXTRIM));
    }
    *trace.last().unwrap()
}

fn locked(at: u64, poll: u8) -> Bench<impl Future<Output = ()>> {
    let mut b = bench_profile::<true, true>();
    b.cycle();
    for i in (0..5).rev() {
        let t = at.wrapping_sub(i * (Q32 << poll));
        let o = observe(&mut b, t, t, 0, poll);
        assert_eq!(o.state, if i == 0 { SYNC } else { FREQ });
    }
    b
}

// Unclamped PI terms in trim units, calculated independently from
// the 100 MHz clock rate. Inputs here are aligned to the Q16 time base.
fn terms(offset: i64, elapsed: u64, poll: u8, locked: bool) -> (i64, i64) {
    let scale = ((1u128 << 56) + 50_000_000) / 100_000_000;
    let rate = u128::from(offset.unsigned_abs()) * scale / (1u128 << (24 + poll));
    let fraction = (u128::from(elapsed) / (1u128 << (16 + poll))).min(65536);
    let integral = rate * fraction / (65536 * if locked { 8 } else { 2 });
    let sign = offset.signum();
    (sign * (rate / 2) as i64, sign * integral as i64)
}

#[test]
fn rfc5905_s11_3_every_poll_transition_scales_the_elapsed_integral() {
    let start = 0u64.wrapping_sub(Q32);
    for old in 4..=10 {
        for new in 4..=10 {
            let period = Q32 << new;
            for dt in [
                1 << 16,
                period / 2,
                period - (1 << 16),
                period,
                period + (1 << 16),
                9 * period,
            ] {
                for off in [-3_000_001, 3_000_001] {
                    let mut b = locked(start, old);
                    let t = start.wrapping_add(dt);
                    let o = observe(&mut b, t, t, off, new);
                    let (slew, freq) = terms(off, dt, new, true);
                    assert_eq!(
                        (o.state, o.synced, signed32(o.trim)),
                        (SYNC, true, slew + freq),
                        "old={old} new={new} dt={dt} off={off}"
                    );
                    // Changing the live setting cannot shorten an active slew.
                    b.poll.set(U::from(old));
                    b.set_now(t.wrapping_add(period - 1));
                    b.cycle();
                    assert_eq!(signed32(b.cycle().trim), slew + freq);
                    b.set_now(t.wrapping_add(period));
                    b.cycle();
                    assert_eq!(signed32(b.cycle().trim), freq);
                }
            }
        }
    }
}

#[test]
fn rfc5905_a5_5_6_trim_limit_keeps_only_the_available_integral_headroom() {
    let limit = i64::from(MAXTRIM);
    // At 16..128 s the frequency-acquisition gain can reach the limit
    // without exceeding STEPT. Find the first saturating offset in Q32.
    for poll in 4..=7 {
        let period = Q32 << poll;
        let mut lo = 0i64;
        let mut hi = 549_755_814i64;
        while lo < hi {
            let mid = (lo + hi) / 2;
            let (s, f) = terms(mid, period, poll, false);
            if s + f >= limit {
                hi = mid;
            } else {
                lo = mid + 1;
            }
        }
        for mag in [lo - 1, lo, lo + 1, 549_755_814] {
            for sign in [-1, 1] {
                let mut b = bench_profile::<true, true>();
                b.cycle();
                observe(&mut b, period, period, 0, poll);
                let o = observe(&mut b, 2 * period, 2 * period, sign * mag, poll);
                let (s, f) = terms(mag, period, poll, false);
                let saved = f.min((limit - s).max(0));
                assert_eq!(signed32(o.trim), sign * (s + f).min(limit));
                b.set_now(3 * period);
                b.cycle();
                assert_eq!(signed32(b.cycle().trim), sign * saved);
                let reverse = observe(&mut b, 3 * period, 3 * period, -sign * mag, poll);
                let reversed = (saved - f).max(-(limit - s).max(0));
                assert_eq!(signed32(reverse.trim), sign * (reversed - s).max(-limit));
                let zero = observe(&mut b, 4 * period, 4 * period, 0, poll);
                assert_eq!(signed32(zero.trim), sign * reversed);
            }
        }
    }
}

#[test]
fn rfc5905_a5_5_6_first_large_correction_is_the_only_step_even_past_panic() {
    for off in [i64::MIN, i64::MAX, 1001 * Q32 as i64, -1001 * Q32 as i64] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let now = u64::MAX - Q32 / 2;
        let first = Selected {
            t4: U::from(now),
            ..sel(true, off as u64, 0)
        };
        let trace = b.event(first, now, 4, SETTLE);
        let steps: Vec<_> = trace.iter().filter(|o| o.step_en).map(|o| o.step).collect();
        assert_eq!(steps, vec![((off as u64) as u128) << 32]);
        let corrected = now.wrapping_add(off as u64);
        assert_eq!(b.corrected_at.get().raw(), corrected as u128);
        let next = corrected.wrapping_add(16 * Q32);
        b.time.set(U::new(((next as u128) << 32) | 1));
        b.tx.send(Selected {
            epoch: U::from(1u16),
            t4: U::from(next),
            ..first
        });
        for _ in 0..SETTLE {
            assert!(!b.cycle().step_en);
        }
        let o = b.cycle();
        assert_eq!((o.state, o.synced, o.trim), (PANIC, false, 0));
        assert_eq!(b.corrected_at.get().raw(), corrected as u128);
    }
}

#[test]
fn rfc5905_s11_2_3_invalid_estimate_cannot_advance_t4_or_block_recovery() {
    for start in [0, u64::MAX - Q32] {
        let mut b = locked(start, 4);
        let now = start.wrapping_add(16 * Q32);
        for stamp in [now, now.wrapping_add(1), now.wrapping_add(100 * Q32)] {
            let invalid = Selected {
                t4: U::from(stamp),
                ..sel(false, u64::MAX / 2, 0)
            };
            let trace = b.event(invalid, now, 10, SETTLE);
            assert!(trace
                .iter()
                .all(|o| o.state == SYNC && o.synced && !o.step_en && o.trim == 0));
            assert_eq!(b.corrected_at.get().raw(), start as u128);
        }
        let fresh = observe(&mut b, now, now, 1_000_000, 4);
        assert!(signed32(fresh.trim) > 0);
        assert_eq!(b.corrected_at.get().raw(), now as u128);
    }
}

#[test]
fn rfc5905_s11_3_frequency_gain_changes_only_after_the_fourth_clean_update() {
    for poll in 4..=10 {
        for off in [-1_234_567, 1_234_567] {
            let mut b = bench_profile::<true, true>();
            b.cycle();
            let period = Q32 << poll;
            let mut freq = 0;
            for i in 0..=7 {
                let t = period * (i + 1);
                let o = observe(&mut b, t, t, off, poll);
                let (slew, delta) = terms(off, if i == 0 { 0 } else { period }, poll, i > 4);
                freq += delta;
                assert_eq!(
                    (o.state, signed32(o.trim)),
                    (if i < 4 { FREQ } else { SYNC }, freq + slew)
                );
            }
        }
    }
}

#[test]
fn rfc5905_s11_3_holdover_preserves_only_frequency_and_resumes_with_capped_gain() {
    for poll in 4..=10 {
        let period = Q32 << poll;
        for off in [-2_000_003, 2_000_003] {
            let mut b = locked(0, poll);
            let accepted = observe(&mut b, period, period, off, poll);
            let (slew, freq) = terms(off, period, poll, true);
            assert_eq!(signed32(accepted.trim), slew + freq);
            let late = 100 * period;
            let stale = observe(&mut b, late, period, -off, poll);
            assert_eq!((stale.synced, signed32(stale.trim)), (false, freq));
            assert_eq!(b.corrected_at.get().raw(), period as u128);
            let recovered = observe(&mut b, late, late, -off, poll);
            assert_eq!((recovered.synced, signed32(recovered.trim)), (true, -slew));
            b.set_now(late + period);
            b.cycle();
            assert_eq!(signed32(b.cycle().trim), 0);
        }
    }
}

#[test]
fn rfc5905_a5_5_6_panic_cannot_refresh_the_watch_timer_or_replay_a_correction() {
    let start = u64::MAX - 450 * Q32 + 1;
    for sign in [-1i64, 1] {
        let mut b = locked(start, 4);
        for age in [16, 899, 900, 901] {
            let t = start.wrapping_add(age * Q32);
            let o = observe(&mut b, t, t, sign * (1000 * Q32 as i64 + 1), 4);
            assert_eq!((o.state, o.synced, o.trim), (PANIC, false, 0));
            assert_eq!(b.corrected_at.get().raw(), start as u128);
            let duplicate = observe(&mut b, t, t, 0, 4);
            assert_eq!(duplicate, o);
        }
        let t = start.wrapping_add(902 * Q32);
        let o = observe(&mut b, t, t, sign * Q32 as i64, 4);
        assert_eq!(
            (o.state, o.synced, signed32(o.trim)),
            (PANIC, false, sign * i64::from(MAXTRIM))
        );
        assert_eq!(b.corrected_at.get().raw(), t as u128);
        let fresh = t + 16 * Q32;
        let o = observe(&mut b, fresh, fresh, 0, 4);
        assert_eq!((o.state, o.synced, o.trim), (PANIC, false, 0));
        let next = fresh + 16 * Q32;
        let o = observe(&mut b, next, next, 0, 4);
        assert_eq!((o.state, o.synced, o.trim), (SYNC, true, 0));
    }
}

#[test]
fn tagged_panic_requires_two_clean_corrections_in_one_generation() {
    // The exported alarm also covers a break in the recovery sequence.
    // A replay of the first good T4 cannot qualify as a second correction.
    for sign in [-1i64, 1] {
        for fault in ["empty", "large", "spike", "panic", "epoch", "notice"] {
            let mut b = locked(0, 4);
            let huge = sign * (1000 * Q32 as i64 + 1);
            let first = observe(&mut b, Q32, Q32, huge, 4);
            assert_eq!((first.state, first.synced), (PANIC, false));
            let mut epoch = 0u16;
            for i in 2u64..=6 {
                let mut time = i * Q32;
                let mut t4 = if i == 3 { 2 * Q32 } else { time };
                let mut offset = 0i64;
                let mut valid = true;
                if i == 4 {
                    match fault {
                        "empty" => valid = false,
                        "large" => offset = sign * Q32 as i64,
                        "spike" => offset = sign * 5_000_000,
                        "panic" => offset = huge,
                        "epoch" => epoch = 1,
                        "notice" => b.leaps.send(U::from(epoch)),
                        _ => unreachable!(),
                    }
                }
                if i == 5 && fault == "notice" {
                    // Finish the command before counting new corrections.
                    epoch = 1;
                    b.time.set(U::new(((time as u128) << 32) | 1));
                    b.cycle();
                    time += Q32 / 2;
                    t4 = time;
                }
                b.time
                    .set(U::new(((time as u128) << 32) | u128::from(epoch)));
                // At the step, the queued selection still carries the old generation.
                b.tx.send(Selected {
                    epoch: U::from(if i == 4 { 0 } else { epoch }),
                    t4: U::from(t4),
                    ..sel(valid, offset as u64, 0)
                });
                for cycle in 0..SETTLE {
                    let o = b.cycle();
                    assert!(!o.step_en);
                    let open = i == 6 && cycle >= 2;
                    assert_eq!(
                        (o.state, o.synced),
                        (if open { SYNC } else { PANIC }, open),
                        "{fault}, i={i}, cycle={cycle}, sign={sign}"
                    );
                }
            }
        }
    }
}

// PANIC counts admissible observations. Crossing the holdover deadline
// independently inhibits the lock output until a correction refreshes it.
#[test]
fn tagged_panic_recovery_across_holdover_and_ignored_observations() {
    const HUGE: i64 = 1000 * Q32 as i64 + 1;
    for poll in [4, 6, 10] {
        let period = Q32 << poll;
        let first = u64::MAX - 2 * period + 1;
        for gap in [8 * period - (1 << 16), 8 * period, 12 * period] {
            for interruption in ["silence", "duplicate", "older", "foreign", "empty"] {
                let mut b = locked(first - 2 * period, poll);
                let t = first - period;
                let fault = observe(&mut b, t, t, HUGE, poll);
                assert_eq!((fault.state, fault.synced), (PANIC, false));
                let good = observe(&mut b, first, first, 0, poll);
                assert_eq!((good.state, good.synced), (PANIC, false));

                if interruption != "silence" {
                    let ignored = Selected {
                        epoch: U::from(u16::from(interruption == "foreign")),
                        t4: U::from(match interruption {
                            "duplicate" => first,
                            "older" => first - 1,
                            _ => first + period,
                        }),
                        ..sel(interruption != "empty", 0, 0)
                    };
                    for o in b.event(ignored, first + period, poll, SETTLE) {
                        assert_eq!((o.state, o.synced, o.step_en), (PANIC, false, false));
                    }
                    assert_eq!(b.corrected_at.get().raw(), u128::from(first));
                }

                let next = first.wrapping_add(gap);
                b.set_now(next);
                for _ in 0..3 {
                    let o = b.cycle();
                    assert_eq!((o.state, o.synced, o.step_en), (PANIC, false, false));
                }
                let correction = Selected {
                    t4: U::from(next),
                    ..sel(true, 0, 0)
                };
                let trace = b.event(correction, next, poll, SETTLE);
                for (i, o) in trace.iter().enumerate() {
                    let release = interruption != "empty" && i >= 2;
                    let lock = release && (gap < 8 * period || i >= 3);
                    assert_eq!(
                        (o.state, o.synced, o.step_en),
                        (if release { SYNC } else { PANIC }, lock, false),
                        "poll={poll}, gap={gap}, {interruption}, cycle={i}"
                    );
                }
                if interruption == "empty" {
                    let last = next + period;
                    let o = observe(&mut b, last, last, 0, poll);
                    assert_eq!((o.state, o.synced), (SYNC, true));
                }
            }
        }
    }
}

#[test]
fn tagged_panic_both_recovery_limits_are_inclusive() {
    for sign in [-1i64, 1] {
        for (limit, jitter) in [
            (4_294_967i64, 0u64),
            (6_000_000, 2_000_000),
            (549_755_814, Q32),
        ] {
            for excess in [0, 1] {
                let mut b = locked(0, 4);
                let huge = sign * (1000 * Q32 as i64 + 1);
                let fault = observe(&mut b, Q32, Q32, huge, 4);
                assert_eq!((fault.state, fault.synced), (PANIC, false));
                for i in 2u64..=5 {
                    let t = i * Q32;
                    let offset = if i == 3 { sign * (limit + excess) } else { 0 };
                    let event = Selected {
                        t4: U::from(t),
                        ..sel(true, offset as u64, jitter)
                    };
                    let trace = b.event(event, t, 4, SETTLE);
                    assert!(trace.iter().all(|o| !o.step_en));
                    let o = trace.last().unwrap();
                    let expected = i >= if excess == 0 { 3 } else { 5 };
                    assert_eq!(
                        (o.state, o.synced),
                        (if expected { SYNC } else { PANIC }, expected),
                        "i={i}, limit={limit}, jitter={jitter}, offset={offset}"
                    );
                }
            }
        }
    }
}

// A large observation after a long quiet interval first enters SPIK.
// PANIC interrupts publication without resetting a previously started slew.
#[test]
fn tagged_watch_and_active_slew_across_panic() {
    for sign in [-1i64, 1] {
        let mut b = locked(0, 4);
        for (second, offset, state, saturated) in [
            (901u64, Q32 as i64, SPIK, false),
            (902, Q32 as i64, SPIK, true),
            (903, 1000 * Q32 as i64 + 1, PANIC, false),
            (904, Q32 as i64, PANIC, true),
        ] {
            let time = second * Q32;
            let o = observe(&mut b, time, time, sign * offset, 4);
            assert_eq!((o.state, o.synced), (state, false));
            if saturated {
                assert_eq!(signed32(o.trim), sign * i64::from(MAXTRIM));
            }
            let expected = match second {
                901 => 0,
                903 => 902,
                _ => second,
            };
            assert_eq!(b.corrected_at.get().raw(), u128::from(expected * Q32));
        }
        // Repeated outliers can affect the loop, but never qualify for release.
        for second in 905..=910 {
            let t = second * Q32;
            let o = observe(&mut b, t, t, sign * 8_589_935, 4);
            assert_eq!((o.state, o.synced), (PANIC, false));
        }
        for second in [911, 912] {
            let t = second * Q32;
            let o = observe(&mut b, t, t, 0, 4);
            let restored = second == 912;
            assert_eq!(
                (o.state, o.synced),
                (if restored { SYNC } else { PANIC }, restored)
            );
        }
    }
}

#[test]
fn rfc5905_s11_3_watch_restarts_at_an_accepted_correction_after_a_spike() {
    const WATCH: u64 = 900 * Q32;
    const TIMER_TICK: u64 = 1 << 16;
    for start in [0u64, 0u64.wrapping_sub(450 * Q32)] {
        for sign in [-1i64, 1] {
            let at = |age| start.wrapping_add(age);
            let mut b = locked(start, 4);
            let excursion = sign * Q32 as i64;
            let spike = at(16 * Q32);
            let ignored = observe(&mut b, spike, spike, excursion, 4);
            assert_eq!((ignored.state, ignored.trim), (SPIK, 0));

            let recovered = at(64 * Q32);
            let clean = observe(&mut b, recovered, recovered, 0, 6);
            assert_eq!((clean.state, clean.synced, clean.trim), (SYNC, true, 0));
            assert_eq!(b.corrected_at.get().raw(), recovered as u128);

            let new_deadline = recovered.wrapping_add(WATCH);
            for now in [at(WATCH), new_deadline.wrapping_sub(TIMER_TICK)] {
                let ignored = observe(&mut b, now, now, excursion, 6);
                assert_eq!((ignored.state, ignored.trim), (SPIK, 0));
                assert_eq!(b.corrected_at.get().raw(), recovered as u128);
            }
            let slew = observe(&mut b, new_deadline, new_deadline, excursion, 6);
            assert_eq!((slew.state, signed32(slew.trim)), (SPIK, sign * i64::from(MAXTRIM)));
            assert_eq!(b.corrected_at.get().raw(), new_deadline as u128);
        }
    }
}

#[test]
fn rfc5905_a5_5_6_persistent_slew_reverses_without_integrator_windup() {
    for sign in [-1i64, 1] {
        let mut b = locked(0, 4);
        let offset = sign * Q32 as i64;
        let first = observe(&mut b, 16 * Q32, 16 * Q32, offset, 4);
        assert_eq!((first.state, first.trim), (SPIK, 0));
        for i in 0..32 {
            let t = (900 + 16 * i) * Q32;
            let off = if i < 16 { offset } else { -offset };
            let o = observe(&mut b, t, t, off, 4);
            assert_eq!(
                (o.state, o.synced, signed32(o.trim)),
                (SPIK, false, off.signum() * i64::from(MAXTRIM))
            );
        }
        let t = (900 + 16 * 32) * Q32;
        let o = observe(&mut b, t, t, 0, 4);
        assert_eq!((o.state, o.synced, o.trim), (SYNC, true, 0));
        // A new excursion needs a new full WATCH interval.
        let t = t + 16 * Q32;
        let o = observe(&mut b, t, t, offset, 4);
        assert_eq!((o.state, o.synced, o.trim), (SPIK, false, 0));
    }
}

#[test]
fn rfc5905_s11_3_holdover_boundaries_preserve_learned_frequency_across_an_era() {
    for poll in 4..=10 {
        let period = Q32 << poll;
        let stamp = 0u64.wrapping_sub(period / 2);
        for offset in [-2_000_003, 2_000_003] {
            let mut board = locked(stamp.wrapping_sub(period), poll);
            let accepted = observe(&mut board, stamp, stamp, offset, poll);
            let (slew, frequency) = terms(offset, period, poll, true);
            assert_ne!(frequency, 0);
            assert_eq!(signed32(accepted.trim), slew + frequency);
            for (age, trim, synced) in [
                (period - 1, slew + frequency, true),
                (period, frequency, true),
                (8 * period - 1, frequency, true),
                (8 * period, frequency, false),
                (8 * period + 1, frequency, false),
            ] {
                let now = stamp.wrapping_add(age);
                // Offer the same previously accepted T4 with a changed
                // offset so a duplicate admitted as fresh is observable.
                let duplicate = observe(&mut board, now, stamp, -offset, poll);
                assert_eq!(
                    (duplicate.state, duplicate.synced, signed32(duplicate.trim)),
                    (SYNC, synced, trim),
                    "poll {poll}, offset {offset}, elapsed {age}"
                );
                assert_eq!(board.corrected_at.get().raw(), u128::from(stamp));
            }
            let now = stamp.wrapping_add(9 * period);
            let resumed = observe(&mut board, now, now, 0, poll);
            assert_eq!((resumed.synced, signed32(resumed.trim)), (true, frequency));
            assert_eq!(board.corrected_at.get().raw(), u128::from(now));
        }
    }
}
