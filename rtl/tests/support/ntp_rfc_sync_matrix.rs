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
    let epoch = u128::from(x.epoch.to_bool());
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
            epoch: Bit::from_bool(i >= 2048),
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
            for epoch in [Bit::Zero, Bit::One] {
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
    for epoch in [Bit::Zero, Bit::One] {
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
