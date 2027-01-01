// SPDX-License-Identifier: Apache-2.0
//! Service step admission and revalidation on the tagged servo.
use super::{bench_profile, sel, Bench, Bit, Future, Obs, Selected, PANIC, Q32, SETTLE, U};
fn d1_offer(
    b: &mut Bench<impl Future<Output = ()>>,
    now: u64,
    epoch: u16,
    update: Selected,
    expected: Option<i64>,
) -> Obs {
    b.time.set(U::new(((now as u128) << 32) | epoch as u128));
    b.poll.set(U::from(6u8));
    assert!(b.tx.ready().to_bool());
    b.tx.send(update);
    let mut trace = Vec::new();
    for cycle in 0..SETTLE {
        let o = b.cycle();
        assert_eq!(o.step_en, cycle == 2 && expected.is_some(), "cycle {cycle}");
        if let Some(delta) = expected {
            assert!(!o.synced);
            if cycle >= 2 {
                assert_eq!(o.step, ((delta as u64) as u128) << 32);
            }
        }
        trace.push(o);
    }
    *trace.last().unwrap()
}

fn supported(t: u64, epoch: u16, offset: i64) -> Selected {
    Selected {
        renewal_quorum: Bit::One,
        step_quorum: Bit::One,
        step_second: U::from((t >> 32) as u32),
        epoch: U::from(epoch),
        t4: U::from(t),
        ..sel(true, offset as u64, 0)
    }
}

#[test]
fn d1_distinct_quorums_and_revalidation() {
    for sign in [-1, 1] {
        let offset = sign * Q32 as i64;
        for start in [400 * Q32, 0u64.wrapping_sub(80 * Q32)] {
            for gap in [65, 66, 192, 193] {
                let mut b = bench_profile::<true, true>();
                b.cycle();
                let t = start - Q32;
                let ok = d1_offer(&mut b, t, 0, supported(t, 0, 0), None);
                assert!(ok.synced);
                let first = d1_offer(&mut b, start, 0, supported(start, 0, offset), None);
                assert!(!first.synced);
                let t = start.wrapping_add(gap * Q32);
                let step = (66..=192).contains(&gap);
                let out = d1_offer(
                    &mut b,
                    t,
                    0,
                    supported(t, 0, offset),
                    step.then_some(offset),
                );
                assert!(!out.synced);
                if !step {
                    continue;
                }
                // A valid update before the clock moves cannot reopen lock.
                let old = t.wrapping_add(1);
                assert!(!d1_offer(&mut b, old, 0, supported(old, 0, 0), None).synced);
                let mut post = t.wrapping_add_signed(offset);
                for i in 0..5 {
                    let mut sample = supported(post, 1, 0);
                    match i {
                        0 => sample.epoch = U::from(0u16),
                        1 => sample.renewal_quorum = Bit::Zero,
                        2 => sample.offset = U::from(4_294_968u64),
                        3 => sample.leap = U::from(1u8),
                        _ => sample.step_quorum = Bit::Zero,
                    }
                    let o = d1_offer(&mut b, post, 1, sample, None);
                    assert_eq!(o.synced, i == 4, "sign={sign} gap={gap} i={i}");
                    post = post.wrapping_add(16 * Q32);
                }
            }
        }
    }
}

#[test]
fn d1_reject_weak_confirmation() {
    for sign in [-1, 1] {
        let off = sign * Q32 as i64;
        for kind in 0..14 {
            let mut b = bench_profile::<true, true>();
            b.cycle();
            let start = 100 * Q32;
            d1_offer(&mut b, Q32, 0, supported(Q32, 0, 0), None);
            d1_offer(&mut b, start, 0, supported(start, 0, off), None);
            let mut epoch = 0;
            let at = 180 * Q32;
            let mut x = supported(at, 0, off);
            let mid = 132 * Q32;
            match kind {
                0 => x.step_quorum = Bit::Zero,
                1 => x.leap = U::from(1u8),
                2 => x.t4 = U::from(start),
                3 => x.step_second = U::from(178u32),
                4 => x.step_second = U::from(181u32),
                5 => x.offset = U::from((-off) as u64),
                6 => x.offset = U::from((off + sign * 34_359_739) as u64),
                7 => x.offset = U::from((sign * (1000 * Q32 as i64 + 1)) as u64),
                8 => x.epoch = U::from(1u16),
                9 => {
                    epoch = 1;
                    x.epoch = U::from(epoch);
                }
                10 => {
                    d1_offer(&mut b, mid, 0, Selected::default(), None);
                }
                11 => {
                    d1_offer(&mut b, mid, 0, supported(mid, 0, 0), None);
                }
                12 => {
                    let o = d1_offer(
                        &mut b,
                        mid,
                        0,
                        supported(mid, 0, sign * 1001 * Q32 as i64),
                        None,
                    );
                    assert_eq!(o.state, PANIC);
                }
                _ => {
                    b.leaps.send(U::from(0u16));
                    b.cycle();
                    b.cycle();
                }
            }
            let o = d1_offer(&mut b, at, epoch, x, None);
            if kind == 7 || kind == 12 {
                assert_eq!(o.state, PANIC);
                for s in [260, 340] {
                    let t = s * Q32;
                    let p = d1_offer(&mut b, t, epoch, supported(t, epoch, off), None);
                    assert_eq!((p.state, p.synced), (PANIC, false));
                }
            }
        }
    }
}

#[test]
fn d1_long_rewind_and_panic_during_requalification() {
    for panic in [false, true] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let delta = -1000 * Q32 as i64;
        for s in [1100, 1200, 1280] {
            let time = s * Q32;
            let sample = supported(time, 0, if s == 1100 { 0 } else { delta });
            let o = d1_offer(&mut b, time, 0, sample, (s == 1280).then_some(delta));
            assert_eq!(o.synced, s == 1100);
        }
        // Fresh, supported observations at and before the repeated second
        // cannot reopen the clock, even after the feedback was consumed.
        for s in [281, 600, 1279, 1280] {
            let t = s * Q32;
            assert!(!d1_offer(&mut b, t, 1, supported(t, 1, 0), None).synced);
        }
        if panic {
            let t = 1281 * Q32;
            let alarm = d1_offer(&mut b, t, 1, supported(t, 1, delta - 1), None);
            assert_eq!((alarm.state, alarm.synced), (PANIC, false));
            let t = 1282 * Q32;
            let once = d1_offer(&mut b, t, 1, supported(t, 1, 0), None);
            assert_eq!((once.state, once.synced), (PANIC, false));
        }
        let t = 1283 * Q32;
        let restored = d1_offer(&mut b, t, 1, supported(t, 1, 0), None);
        assert!(restored.synced);
    }
}

#[test]
fn d1_holdover_uses_full_fraction_across_era() {
    for poll in 4..=10 {
        let deadline = 8 * (Q32 << poll);
        for low in [1, 14_517, 65_535] {
            // The interval crosses the 32-bit seconds wrap. Subtracting
            // separately rounded dates would lose lock one tick too early.
            let start = 0u64.wrapping_sub(Q32) + low;
            let mut b = bench_profile::<true, true>();
            b.cycle();
            let update = b.event(supported(start, 0, 0), start, poll, SETTLE);
            assert!(update.last().unwrap().synced);
            for age in [deadline - 516, deadline - 1, deadline, deadline + 1] {
                b.set_now(start.wrapping_add(age));
                b.cycle();
                let o = b.cycle();
                assert_eq!(o.synced, age < deadline, "poll={poll} low={low} age={age}");
                assert!(!o.step_en);
                assert_eq!(b.corrected_at.get().raw() as u64, start);
            }
        }
    }
}

#[test]
fn d1_holdover_renewal_on_expiry_requires_a_fresh_correction() {
    for poll in 4..=10 {
        for fresh in [true, false] {
            let start = 0u64.wrapping_sub(Q32) + 14517;
            let deadline = start.wrapping_add(8 * (Q32 << poll));
            let mut b = bench_profile::<true, true>();
            b.cycle();
            let update = b.event(supported(start, 0, 0), start, poll, SETTLE);
            assert!(update.last().unwrap().synced);
            // The input FIFO takes one cycle. The old date is still valid
            // when the replacement is offered, then expires on admission.
            b.set_now(deadline - 172);
            let t4 = if fresh { deadline - 172 } else { start };
            b.tx.send(supported(t4, 0, 0));
            assert!(b.cycle().synced);
            b.set_now(deadline);
            assert!(b.cycle().synced);
            for _ in 0..SETTLE {
                let o = b.cycle();
                assert_eq!(o.synced, fresh, "poll={poll} fresh={fresh}");
                assert!(!o.step_en);
                let expected = if fresh { deadline } else { start };
                assert_eq!(b.corrected_at.get().raw() as u64, expected);
            }
        }
    }
}

#[test]
fn d1_new_replies_with_unchanged_minimum() {
    for sign in [-1, 1] {
        let off = sign * Q32 as i64;
        for start in [400 * Q32, 0u64.wrapping_sub(80 * Q32)] {
            for gap in [65, 66, 192, 193] {
                for kind in 0..8 {
                    let mut b = bench_profile::<true, true>();
                    b.cycle();
                    let t = start - Q32;
                    let first = d1_offer(&mut b, t, 0, supported(t, 0, 0), None);
                    assert!(first.synced);
                    let mut duplicate = supported(start, 0, off);
                    duplicate.step_refresh = Bit::One;
                    duplicate.t4 = U::from(t);
                    // A reused minimum cannot take a locked clock into SPIK.
                    assert!(d1_offer(&mut b, start, 0, duplicate, None).synced);
                    let spike = d1_offer(&mut b, start, 0, supported(start, 0, off), None);
                    assert!(!spike.synced);
                    let now = start.wrapping_add(gap * Q32);
                    let mut next = supported(now, 0, off);
                    next.step_refresh = Bit::One;
                    next.t4 = U::from(start);
                    match kind {
                        0 => (),
                        1 => next.step_refresh = Bit::Zero,
                        2 => next.renewal_quorum = Bit::Zero,
                        3 => next.step_quorum = Bit::Zero,
                        4 => next.leap = U::from(1u8),
                        5 => next.offset = U::from((off + 34_359_739) as u64),
                        6 => next.epoch = U::from(1u16),
                        _ => next.step_second = U::from(((now >> 32) as u32).wrapping_sub(2)),
                    }
                    let pass = kind == 0 && (66..=192).contains(&gap);
                    let out = d1_offer(&mut b, now, 0, next, pass.then_some(off));
                    assert!(!out.synced);
                    if pass {
                        let after = now.wrapping_add(2 * Q32);
                        let mut sample = supported(after, 1, 0);
                        sample.renewal_quorum = Bit::Zero;
                        assert!(!d1_offer(&mut b, after, 1, sample, None).synced);
                        sample.renewal_quorum = Bit::One;
                        sample.step_refresh = Bit::One;
                        // Revalidation requires a fresh filtered T4.
                        assert!(!d1_offer(&mut b, after, 1, sample, None).synced);
                        let fresh = after.wrapping_add(Q32);
                        assert!(d1_offer(&mut b, fresh, 1, supported(fresh, 1, 0), None).synced);
                    }
                }
            }
        }
    }
}
