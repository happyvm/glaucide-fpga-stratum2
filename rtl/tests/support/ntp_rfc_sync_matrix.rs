// SPDX-License-Identifier: Apache-2.0
use super::{
    advertised_dispersion, bench_for_epoch, sel, unsynced, Bench, Selected, Snap, NOW, PREC, REFS,
    SYNC_TIMEOUT_Q32,
};
use txhdl::types::{Bit, U};

const SECOND: u64 = 1 << 32;

fn publish(
    b: &mut Bench,
    x: Selected,
    now: u64,
    corrected: u64,
    precision: u8,
    locked: bool,
) -> Snap {
    let epoch = x.epoch.raw();
    b.time.set(U::new((u128::from(now) << 32) | epoch));
    b.prec.set(U::from(precision));
    b.corrected_at.set(U::from(corrected));
    b.servo.set(Bit::from_bool(locked));
    b.push(x);
    b.settle()
}

#[test]
fn rfc5905_s12_root_fields_match_wide_arithmetic_through_a_mixed_stream() {
    let mut b = bench_for_epoch::<true>();
    let mut state = 0x5905_1200_0014_u64;
    let mut next = || {
        state = state.wrapping_mul(6364136223846793005).wrapping_add(1);
        state
    };
    for i in 0..4096u64 {
        // Old and new epochs represent startup and a controlled clock step.
        // T4 can be slightly ahead of now at the step boundary.
        let now = 0u64.wrapping_sub(128 * SECOND).wrapping_add(i * SECOND / 4);
        let age = [
            0,
            1,
            1 << 16,
            SECOND - 1,
            SECOND,
            7 * SECOND,
            1024 * SECOND - 1,
        ][i as usize % 7];
        let future = i % 17 == 0;
        let t4 = if future {
            now.wrapping_add(age)
        } else {
            now.wrapping_sub(age)
        };
        let corrected = now.wrapping_sub(9 * i);
        let root_delay = if i % 3 == 0 {
            u32::MAX - 7
        } else {
            (next() >> 33) as u32
        };
        let delay = if i % 13 == 0 {
            u64::MAX
        } else {
            next() & 0x3f_ffff_ffff
        };
        let x = Selected {
            epoch: U::from(u16::from(i >= 2048)),
            peer: U::from((i & 3) as u8),
            stratum: U::from((i % 14 + 1) as u8),
            t4: U::from(t4),
            delay: U::from(delay),
            offset: U::from(next()),
            jitter: U::from(next() >> 28),
            disp: U::from(next() >> 27),
            root_delay: U::from(root_delay),
            root_disp: U::from((next() >> 32) as u32),
            ..sel()
        };
        let prec = i as u8;
        let observed = publish(&mut b, x, now, corrected, prec, true);
        let rounded = (i128::from(root_delay as i32) + i128::from(delay.div_ceil(1 << 16)))
            .min(i128::from(i32::MAX)) as i32 as u32;
        assert_eq!(
            observed,
            Snap {
                synced: true,
                stratum: (i % 14 + 2) as u8,
                ref_id: REFS[i as usize & 3],
                ref_ts: (corrected & 0xffff_ffff_0000_0000).max(1),
                root_delay: rounded,
                root_disp: advertised_dispersion(x, if future { 0 } else { age }, prec),
                leap: 0
            },
            "event {i}"
        );
    }
}

#[test]
fn rfc5905_s7_3_every_source_stratum_with_and_without_servo_lock() {
    let mut b = bench_for_epoch::<true>();
    // End each triplet with a valid new source to verify immediate recovery.
    for source_stratum in 0..=u8::MAX {
        for locked in [false, true] {
            for epoch in [U::from(0u16), U::from(1u16)] {
                let x = Selected {
                    epoch,
                    stratum: U::from(source_stratum),
                    ..sel()
                };
                let observed = publish(&mut b, x, NOW, NOW, PREC, locked);
                let valid = locked && (1..=14).contains(&source_stratum);
                if valid {
                    assert_eq!(
                        (observed.synced, observed.stratum, observed.leap),
                        (true, source_stratum + 1, 0)
                    );
                } else {
                    assert!(unsynced(observed));
                }
                let available = publish(&mut b, Selected { epoch, ..sel() }, NOW, NOW, PREC, true);
                assert_eq!(
                    (available.synced, available.stratum, available.leap),
                    (true, 2, 0)
                );
            }
        }
    }
}

#[test]
fn rfc5905_s12_reference_age_boundary_is_independent_of_sample_age_and_peer() {
    for epoch in [U::from(0u16), U::from(1u16)] {
        let mut b = bench_for_epoch::<true>();
        for peer in 0..4u8 {
            for correction in [NOW, 0u64.wrapping_sub(SECOND / 2)] {
                for sample_age in [0, SECOND - 1, SECOND, 512 * SECOND, 1023 * SECOND] {
                    for elapsed in [SYNC_TIMEOUT_Q32 - 1, SYNC_TIMEOUT_Q32, SYNC_TIMEOUT_Q32 + 1] {
                        let now = correction.wrapping_add(elapsed);
                        let x = Selected {
                            epoch,
                            peer: U::from(peer),
                            t4: U::from(now.wrapping_sub(sample_age)),
                            ..sel()
                        };
                        let actual = publish(&mut b, x, now, correction, PREC, true);
                        if elapsed <= SYNC_TIMEOUT_Q32 {
                            assert!(actual.synced);
                            assert_eq!(
                                (actual.ref_id, actual.ref_ts, actual.root_disp),
                                (
                                    REFS[peer as usize],
                                    correction & 0xffff_ffff_0000_0000,
                                    advertised_dispersion(x, sample_age, PREC)
                                )
                            );
                        } else {
                            assert!(unsynced(actual));
                        }
                    }
                }
            }
        }
    }
}

#[test]
fn rfc5905_s6_synchronised_reference_time_is_known_in_second_zero() {
    let mut b = bench_for_epoch::<true>();
    // The local clock has already been corrected one quarter of a second
    // into the new era. Zero on the wire would mean unknown/unset time.
    let corrected = SECOND / 4;
    let x = Selected {
        t4: U::from(corrected),
        ..sel()
    };
    let result = publish(&mut b, x, corrected + 1, corrected, PREC, true);
    assert!(result.synced);
    assert_eq!(
        result.ref_ts, 1,
        "the zero marker when a correction is known"
    );
}

const DAY: u64 = 86_400 * SECOND;
// One cycle to load the second, 17 reduction stages (16 down to 0), then the
// Rust simulator samples the output driven from the updated registers.
const CALENDAR_LIMIT: usize = 1 + 17 + 1;

fn calendar_at(time: u64, vote: u8) -> Bench {
    let mut b = bench_for_epoch::<true>();
    b.set_time(time);
    b.corrected_at.set(U::from(time));
    b.push(Selected {
        leap: U::from(vote),
        t4: U::from(time),
        ..sel()
    });
    b.run(CALENDAR_LIMIT);
    b
}

#[test]
fn calendar_covers_each_month_end_for_both_votes() {
    // Count civil month lengths independently of the RTL day-of-cycle table.
    let mut start = 3_155_673_600 * SECOND; // 2000-01-01 UTC
    let mut boundaries = Vec::new();
    for year in 2000..=2003 {
        let feb = if year == 2000 { 29 } else { 28 };
        for days in [31, feb, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31] {
            start += days * DAY;
            boundaries.push(start);
        }
    }
    boundaries.push(1_963_904 * SECOND); // 2036-03-01, after era rollover
    boundaries.push(2_021_563_904 * SECOND); // 2100-03-01, no February 29
    for end in boundaries {
        for vote in [1, 2] {
            for (before, expected) in [(DAY + SECOND, 0), (DAY, vote), (SECOND, vote), (0, 0)] {
                let state = calendar_at(end - before, vote).snap();
                assert_eq!(
                    (state.synced, state.stratum, state.leap),
                    (true, 2, expected),
                    "month boundary {} minus {} seconds, LI vote {vote}",
                    end / SECOND,
                    before / SECOND
                );
            }
        }
    }
}

#[test]
fn calendar_crosses_midnight_without_a_new_vote() {
    const TICK: u64 = 172; // 40 ns rounded to Q32
    for seconds in [3_158_352_000, 1_963_904, 2_021_563_904] {
        let end = seconds * SECOND; // 2000-02-01, 2036-03-01, 2100-03-01 UTC
        for vote in [1, 2] {
            for (edge, opening) in [(end - DAY, true), (end, false)] {
                let mut time = edge - TICK;
                let mut b = calendar_at(time, vote);
                let before = b.snap();
                assert_eq!(
                    (before.synced, before.stratum, before.ref_id, before.leap),
                    (true, if opening { 2 } else { 0x22 }, REFS[0], if opening { 0 } else { vote })
                );
                // Closing clears LI immediately. Opening may take up to one
                // calendar calculation, but an announced vote must persist.
                let mut expected = 0;
                for sample in 1..=36 {
                    time += TICK;
                    b.set_time(time);
                    b.run(1);
                    let state = b.snap();
                    if opening && (state.leap == vote || sample == CALENDAR_LIMIT) {
                        expected = vote;
                    }
                    // Closing clears public LI independently of the internal
                    // guard, held for 31 discipline edges across midnight.
                    let status = if !opening && sample <= 31 { 0x22 } else { 2 };
                    assert_eq!(
                        (state.synced, state.stratum, state.ref_id, state.leap),
                        (true, status, REFS[0], expected),
                        "month boundary {seconds}, opening {opening}, vote {vote}, sample {sample}"
                    );
                }
            }
        }
    }
}

#[test]
fn leap_vote_changes_with_its_peer_even_when_the_stratum_is_unchanged() {
    let now = 3_158_351_999 * SECOND;
    for (old, new) in [(0u8, 1u8), (1, 0), (0, 2), (2, 0), (1, 2), (2, 1)] {
        let mut b = calendar_at(now, old);
        let first = b.snap();
        assert_eq!((first.synced, first.ref_id, first.leap), (true, REFS[0], old));
        b.push(Selected {
            peer: U::from(1u8),
            leap: U::from(new),
            t4: U::from(now),
            ..sel()
        });
        let last = Snap { ref_id: REFS[1], leap: new, ..first };
        let mut published = false;
        let mut early = 0;
        for _ in 0..8 {
            let state = b.snap();
            published |= state == last;
            assert_eq!(state, if published { last } else { first });
            if !published && b.clock_li.get().raw() == u128::from(new) {
                early += 1;
            }
            b.run(1);
        }
        assert!(published);
        assert_eq!(early, 3, "the clock vote must not wait for the publication pipeline");
    }
}

#[test]
fn leap_vote_survives_grace_until_the_alarm_is_published() {
    let now = 1_963_903 * SECOND;
    for vote in [1, 2] {
        for lose_lock in [false, true] {
            let mut b = calendar_at(now, vote);
            b.push(Selected::default());
            // Hold time fixed until the registered input has been consumed.
            b.run(1);
            b.set_time(now + super::SELECTION_GRACE_Q32 - 1);
            let held = b.settle();
            assert_eq!((held.synced, held.stratum, held.leap), (true, 2, vote));
            if lose_lock {
                b.servo.set(Bit::Zero);
            } else {
                b.set_time(now + super::SELECTION_GRACE_Q32);
            }
            let mut alarm = false;
            for _ in 0..8 {
                b.run(1);
                let state = b.snap();
                alarm |= !state.synced;
                if alarm {
                    assert!(unsynced(state));
                } else {
                    assert_eq!((state.stratum, state.leap), (2, vote));
                }
                assert_eq!(state.ref_id, held.ref_id);
            }
            assert!(alarm);
        }
    }
}
