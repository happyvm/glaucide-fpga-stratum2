// SPDX-License-Identifier: Apache-2.0
//! Tests of the servo (T4.5): bit exact against the Python model's vectors
//! (`tools/golden/ntpclient/vectors/servo.txt`), the timing of the ports
//! (cycles per event, step pulse, back-pressure), saturation and
//! anti-windup, `valid = 0` events, and a short closed loop with the real
//! `DisciplinedClock` (trim latency, exact step).
#[path = "support/cosim.rs"]
mod cosim;
use cosim::Running;
use ntp_fpga::clock::{DisciplinedClock, INCR, MAXTRIM as CLK_MAXTRIM};
use ntp_fpga::ntp_types::Selected;
use ntp_fpga::servo::{
    process_cycles, Servo, ServoOf, CQ, CS, FREQ, MAXTRIM, NSET, PANIC, SPIK, STEPT_Q, SYNC,
};
use std::future::Future;
use txhdl::comp::{chan, join2, signal, DefaultClock, In, Out, Tx, Unit};
use txhdl::types::{Bit, U};

#[path = "support/ntp_rfc_discipline.rs"]
mod rfc_discipline;
#[path = "support/servo_step.rs"]
mod step;

const Q32: u64 = 1 << 32;
const M96: u128 = (1u128 << 96) - 1;
/// Longest processing (poll 10) plus margin.
const SETTLE: usize = 70;

use txhdl::comp::Clock;
crate::cosim::replay_combination!(above_step, ntp_fpga::servo::above_step, (th: U<64>) -> Bit);
crate::cosim::replay_combination!(above_panic, ntp_fpga::servo::above_panic, (th: U<64>) -> Bit);

#[test]
fn signed_threshold_boundaries_and_extreme_offsets() {
    use ntp_fpga::servo::PANICT_Q;
    let mut offsets=vec![0,1,u64::MAX,1u64<<63,(1u64<<63)-1,1u64<<32,u64::MAX-(1u64<<32)+1];
    for k in [STEPT_Q,PANICT_Q] {
        for d in [k-1,k,k+1] {offsets.push(d);offsets.push(d.wrapping_neg());}
    }
    let mut rng=0x9e3779b97f4a7c15u64;
    for _ in 0..10_000 {rng^=rng<<13;rng^=rng>>7;rng^=rng<<17;offsets.push(rng);}
    for th in offsets {
        let a=(th as i64).unsigned_abs();
        assert_eq!(above_step(U::from(th)).to_bool(),a>STEPT_Q,"{th:016x}");
        assert_eq!(above_panic(U::from(th)).to_bool(),a>PANICT_Q,"{th:016x}");
    }
    for off in [STEPT_Q-1,STEPT_Q,STEPT_Q+1,(STEPT_Q-1).wrapping_neg(),STEPT_Q.wrapping_neg(),(STEPT_Q+1).wrapping_neg(),1u64<<63] {
        let mut b=bench();b.cycle();
        let obs=b.event(sel(true,off,0),1000*Q32,4,SETTLE);
        assert_eq!(obs.iter().filter(|o|o.step_en).count(),usize::from((off as i64).unsigned_abs()>STEPT_Q));
    }
}

fn q32(s: f64) -> u64 {
    (s * Q32 as f64).round() as i64 as u64
}

fn sel(valid: bool, offset: u64, jitter: u64) -> Selected {
    Selected {
        valid: Bit::from_bool(valid),
        offset: U::<64>::from(offset),
        jitter: U::<64>::from(jitter),
        ..Default::default()
    }
}

fn signed32(w: u32) -> i64 {
    w as i32 as i64
}

// ------------------------------------------------------------ bench

/// Outputs of the unit in one cycle.
#[derive(Clone, Copy, Debug, PartialEq)]
struct Obs {
    trim: u32,
    step: u128,
    step_en: bool,
    state: u8,
    synced: bool,
}

struct Bench<F: Future<Output = ()>> {
    tx: Tx<Selected>,
    leaps: Tx<U<16>>,
    poll: Out<U<8>>,
    time: Out<U<96>>,
    o_trim: In<U<32>>,
    o_step: In<U<96>>,
    o_se: In<Bit>,
    o_state: In<U<3>>,
    o_synced: In<Bit>,
    corrected_at: In<U<64>>,
    sim: Running<F>,
}

fn bench() -> Bench<impl Future<Output = ()>> {
    bench_profile::<false, false>()
}

fn bench_profile<const TAGGED: bool, const DEDUP: bool>() -> Bench<impl Future<Output = ()>> {
    bench_dated::<TAGGED, DEDUP, ()>()
}

fn bench_dated<const TAGGED: bool, const DEDUP: bool, F: ntp_fpga::servo::StartFloor + 'static>()
    -> Bench<impl Future<Output = ()>>
{
    let (tx, rx) = chan::<Selected, DefaultClock>();
    let (poll, poll_i) = signal::<U<8>, DefaultClock>();
    let (time, time_i) = signal::<U<96>, DefaultClock>();
    let (t_o, o_trim) = signal::<U<32>, DefaultClock>();
    let (s_o, o_step) = signal::<U<96>, DefaultClock>();
    let (e_o, o_se) = signal::<Bit, DefaultClock>();
    let (st_o, o_state) = signal::<U<3>, DefaultClock>();
    let (sy_o, o_synced) = signal::<Bit, DefaultClock>();
    let (correction_o, corrected_at) = signal::<U<64>, DefaultClock>();
    let u: &'static mut ServoOf<TAGGED, DEDUP, F> = Box::leak(Box::default());
    let (leaps, notices) = chan::<U<16>, DefaultClock>();
    let sim = Running::new(cosim::replay_run!(u, (rx, poll_i, time_i, notices), (t_o, s_o, e_o, st_o, sy_o, correction_o)));
    poll.set(U::<8>::from(6u8));
    time.set(U::<96>::from(0u32));
    Bench {
        tx,
        leaps,
        poll,
        time,
        o_trim,
        o_step,
        o_se,
        o_state,
        o_synced,
        corrected_at,
        sim,
    }
}

impl<F: Future<Output = ()>> Bench<F> {
    /// One cycle; returns the outputs presented during it.
    fn cycle(&mut self) -> Obs {
        self.sim.cycle();
        Obs {
            trim: self.o_trim.get().raw() as u32,
            step: self.o_step.get().raw(),
            step_en: self.o_se.get().to_bool(),
            state: self.o_state.get().raw() as u8,
            synced: self.o_synced.get().to_bool(),
        }
    }

    fn set_now(&mut self, now: u64) {
        self.time.set(U::<96>::new((now as u128) << 32));
    }

    /// Pushes one event in the next cycle (time = `now` held) and runs
    /// `n` cycles; returns the outputs of every cycle (index 0 = the cycle
    /// in which the event is offered).
    fn event(&mut self, s: Selected, now: u64, poll: u8, n: usize) -> Vec<Obs> {
        self.set_now(now);
        self.poll.set(U::<8>::from(poll));
        assert!(self.tx.ready().to_bool(), "channel full");
        self.tx.send(s);
        (0..n).map(|_| self.cycle()).collect()
    }
}

// ------------------------------------------------------------ vectors

#[test]
fn vectors_bit_exact() {
    let p = format!(
        "{}/../tools/golden/ntpclient/vectors/servo.txt",
        env!("CARGO_MANIFEST_DIR")
    );
    let text = std::fs::read_to_string(&p).unwrap_or_else(|e| panic!("{p}: {e}"));
    let mut b: Option<Bench<_>> = None;
    let mut name = String::new();
    let (mut n_ev, mut n_at, mut n_step) = (0, 0, 0);
    for (ln, l) in text.lines().enumerate() {
        let f: Vec<&str> = l.split_whitespace().collect();
        if f.is_empty() || f[0].starts_with('#') {
            continue;
        }
        let hx = |s: &str| u128::from_str_radix(s, 16).unwrap();
        let ctx = format!("{name}, line {}: {l}", ln + 1);
        match f[0] {
            "reset" => {
                b = Some(bench());
                name = f[1].to_string();
            }
            "ev" => {
                let bb = b.as_mut().unwrap();
                let valid = f[1] == "1";
                let now = hx(f[4]) as u64;
                let poll: u8 = f[5].parse().unwrap();
                let obs = bb.event(
                    sel(valid, hx(f[2]) as u64, hx(f[3]) as u64),
                    now,
                    poll,
                    SETTLE,
                );
                let pulses = obs.iter().filter(|o| o.step_en).count();
                let want_se = f[8] == "1";
                assert_eq!(pulses, want_se as usize, "step_en pulses, {ctx}");
                let last = *obs.last().unwrap();
                let want = Obs {
                    trim: hx(f[6]) as u32,
                    step: hx(f[7]),
                    step_en: false,
                    state: f[9].parse().unwrap(),
                    synced: f[10] == "1",
                };
                assert_eq!(last, want, "{ctx}");
                // The state never takes the value 1 (FSET) nor > 5, and the
                // trim is always within the clamp.
                for o in &obs {
                    assert!(o.state != 1 && o.state <= 5, "{ctx}");
                    assert!(signed32(o.trim).abs() <= MAXTRIM as i64, "{ctx}");
                }
                n_ev += 1;
                n_step += pulses;
            }
            "at" => {
                let bb = b.as_mut().unwrap();
                bb.set_now(hx(f[1]) as u64);
                bb.cycle();
                let o = bb.cycle();
                assert_eq!((o.trim, o.synced), (hx(f[2]) as u32, f[3] == "1"), "{ctx}");
                n_at += 1;
            }
            _ => panic!("bad line {ctx}"),
        }
    }
    println!("{n_ev} events, {n_at} time checks, {n_step} steps");
    assert!(n_ev > 400 && n_at > 50 && n_step >= 3);
}

// ------------------------------------------------------------ timing

/// Slew magnitude of a first (integral-free) update: min(c >> 1, MAXTRIM).
fn first_slew(off: u64, poll: u8) -> i64 {
    let a = (off as i64).unsigned_abs() as u128;
    let c = ((a * CQ as u128) >> CS) >> poll;
    let sm = (c >> 1).min(MAXTRIM as u128) as i64;
    if (off as i64) < 0 {
        -sm
    } else {
        sm
    }
}

#[test]
fn cycles_per_event() {
    for poll in [0u8, 4, 5, 6, 7, 8, 9, 10, 200] {
        let pn = poll.clamp(4, 10);
        let mut b = bench();
        for _ in 0..3 {
            b.cycle();
        }
        let off = q32(0.050);
        let obs = b.event(sel(true, off, q32(1e-4)), 1000 * Q32, poll, 80);
        // P: the cycle the event is popped = the cycle before the state
        // shows FREQ.
        let s1 = obs.iter().position(|o| o.state == FREQ).unwrap();
        let p = s1 - 1;
        let t1 = obs.iter().position(|o| o.trim != 0).unwrap();
        assert_eq!((t1 - p) as u64, process_cycles(pn), "poll {poll}");
        assert_eq!(process_cycles(pn), 51 + pn as u64);
        assert!(process_cycles(pn) <= 61);
        assert_eq!(signed32(obs[t1].trim), first_slew(off, pn), "poll {poll}");
        assert!(obs[..t1].iter().all(|o| o.trim == 0));
        assert!(obs.iter().all(|o| !o.step_en));
        println!(
            "poll {poll}: pop at offer+{p}, trim after {} cycles",
            t1 - p
        );
    }
}

#[test]
fn back_to_back_events_are_paced() {
    let mut b = bench();
    b.set_now(1000 * Q32);
    b.poll.set(U::<8>::from(6u8));
    // Two events queued at once (the channel holds one; the second is sent
    // as soon as there is room).
    let mut pending = vec![sel(true, q32(-0.002), 0), sel(true, q32(0.030), 0)];
    let mut states = vec![];
    let mut trims = vec![];
    for t in 0..200 {
        if !pending.is_empty() && b.tx.ready().to_bool() {
            b.tx.send(pending.remove(0));
        }
        let o = b.cycle();
        states.push(o.state);
        trims.push((t, o.trim));
    }
    // The first result shows in cycle t; the second event is popped in that
    // same cycle (the unit is IDLE again), which drops the first slew from
    // t + 1 (trim = freq), and its result shows process_cycles later.
    let changes: Vec<usize> = trims
        .windows(2)
        .filter(|w| w[0].1 != w[1].1)
        .map(|w| w[1].0)
        .collect();
    assert_eq!(changes.len(), 3, "{changes:?}");
    assert_eq!(changes[1], changes[0] + 1);
    assert_eq!((changes[2] - changes[0]) as u64, process_cycles(6));
    assert_eq!(*states.last().unwrap(), FREQ);
}

#[test]
fn step_pulse_is_one_cycle() {
    let mut b = bench();
    b.cycle();
    let off = q32(-0.5);
    let obs = b.event(sel(true, off, 0), 77 * Q32, 6, 20);
    let pulses: Vec<usize> = (0..obs.len()).filter(|&i| obs[i].step_en).collect();
    assert_eq!(pulses.len(), 1);
    let i = pulses[0];
    // The step shows with the state change (P + 1).
    assert_eq!(obs[i].state, FREQ);
    assert_eq!(obs[i - 1].state, NSET);
    assert_eq!(obs[i].step, ((off as i64 as i128) << 32) as u128 & M96);
    assert_eq!(obs[i].trim, 0);
    // The step word is held afterwards, without the pulse.
    assert_eq!(obs.last().unwrap().step, obs[i].step);
    // A second big offset (now in FREQ) is never stepped: SPIK.
    let o2 = b.event(sel(true, q32(0.5), 0), 141 * Q32, 6, 20);
    assert!(o2.iter().all(|o| !o.step_en));
    assert_eq!(o2.last().unwrap().state, SPIK);
}

// ------------------------------------------------------------ behaviour

#[test]
fn cold_start_compares_the_corrected_date_modulo_one_ntp_era() {
    use ntp_fpga::config::{BoardFrance, ConfigSet, ServerCmac};
    use std::marker::PhantomData;
    type Mixed = ServerCmac<BoardFrance>;
    let floor = 3_944_678_400 * Q32;
    assert_eq!(Mixed::acquisition_floor(), Some(3_944_678_400));
    for (target, allowed) in [
        (floor - 1, false),
        (floor, true),
        (floor + 1, true),
        (u64::MAX, true),
        (0, true),
        (1, true),
        (floor.wrapping_add((1 << 63) - 1), true),
        (floor.wrapping_add(1 << 63), false),
        (floor.wrapping_add((1 << 63) + 1), false),
    ] {
        let mut b = bench_dated::<true, true, PhantomData<Mixed>>();
        b.cycle();
        let now = 123 * Q32 + Q32 / 4;
        let off = target.wrapping_sub(now);
        let obs = b.event(sel(true, off, 0), now, 4, SETTLE);
        let steps: Vec<_> = obs.iter().filter(|o| o.step_en).collect();
        assert_eq!(steps.len(), usize::from(allowed), "target {target:#x}");
        assert!(obs.iter().all(|o| !o.synced && o.trim == 0));
        if allowed {
            assert_eq!(steps[0].step, (off as u128) << 32);
            assert_eq!(obs.last().unwrap().state, FREQ);
            assert_eq!(b.corrected_at.get().raw(), target as u128);
        } else {
            assert!(obs.iter().all(|o| o.state == NSET));
            assert_eq!(b.corrected_at.get().raw(), 0);
        }
    }
}

#[test]
fn cold_start_rejects_small_errors_too_and_can_then_synchronise() {
    use ntp_fpga::config::BoardFrance;
    use std::marker::PhantomData;
    let floor = 3_944_678_400 * Q32;
    let mut b = bench_dated::<true, true, PhantomData<BoardFrance>>();
    b.cycle();
    // At +1 LSB the candidate is at the floor but the slew-only clock
    // would still publish a timestamp one LSB below it.
    let obs = b.event(sel(true, 1, 0), floor - 1, 4, SETTLE);
    assert!(obs.iter().all(|o| !o.step_en && !o.synced && o.state == NSET));
    // Both sides of the step threshold must remain in NSET. Dropped
    // estimates must not consume the T4 of a subsequent valid selection.
    for off in [q32(-0.2), q32(-0.001), u64::MAX] {
        let obs = b.event(sel(true, off, 0), floor, 4, SETTLE);
        assert!(obs.iter().all(|o| !o.step_en && !o.synced && o.state == NSET && o.trim == 0));
    }
    for i in 0..=4 {
        let sample = Selected { t4: U::from(i as u64), ..sel(true, 0, 0) };
        let obs = b.event(sample, floor + i * 16 * Q32, 4, SETTLE);
        assert_eq!(obs.last().unwrap().state, if i < 4 { FREQ } else { SYNC });
        assert!(obs.last().unwrap().synced);
    }
    // Once acquired, an offset that crosses the floor must still trigger
    // the usual PANIC treatment.
    let panic = Selected { t4: U::from(5u64), ..sel(true, q32(-2000.), 0) };
    let obs = b.event(panic, floor + 80 * Q32, 4, SETTLE);
    assert_eq!(obs.last().unwrap().state, PANIC);
    assert!(!obs.last().unwrap().synced);
}

#[test]
fn rfc5905_s11_2_3_only_strictly_newer_t4_can_drive_the_clock_across_peers() {
    // Alternate peers and cross the era boundary. A stale selection would
    // trigger PANIC if it reached the clock discipline state machine.
    for base in [1000 * Q32, u64::MAX - 2] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let first = Selected { t4: U::from(base), ..sel(true, 0, 0) };
        b.event(first, base, 4, SETTLE);
        for i in 0..4u64 {
            let last = base.wrapping_add(i);
            let now = base.wrapping_add((i + 1) * Q32);
            for old in [last, last.wrapping_sub(1), last.wrapping_sub(Q32), last ^ (1 << 63)] {
                let stale = Selected {
                    peer: U::from((3 - i) as u8),
                    t4: U::from(old),
                    ..sel(true, 2000 * Q32, 0)
                };
                let ignored = b.event(stale, now, 4, SETTLE);
                assert!(ignored.iter().all(|o| o.state == FREQ && !o.step_en && o.trim == 0),
                    "stale T4 {old:#018x} after {last:#018x}");
            }
            let next = Selected {
                peer: U::from(i as u8),
                t4: U::from(last.wrapping_add(1)),
                ..sel(true, 0, 0)
            };
            let obs = b.event(next, now, 4, SETTLE);
            assert_eq!(obs.last().unwrap().state, if i == 3 { SYNC } else { FREQ });
        }
    }
}

#[test]
fn repeated_estimates_do_not_acquire_lock_or_extend_holdover() {
    let mut b = bench_profile::<true, true>();
    b.cycle();
    let now = 1000 * Q32;
    let mut s = Selected {
        peer: U::from(1u8),
        t4: U::from(now),
        ..sel(true, 0, 0)
    };
    // A discarded selection must not consume this peer/T4 pair.
    let invalid = Selected { valid: Bit::Zero, ..s };
    assert_eq!(b.event(invalid, now, 4, SETTLE).last().unwrap().state, NSET);
    for refresh in 0..8u32 {
        s.root_disp = U::from(refresh);
        let obs = b.event(s, now + u64::from(refresh) * Q32, 4, SETTLE);
        assert_eq!(obs.last().unwrap().state, FREQ);
    }

    // Four strictly newer estimates are needed across peer switches.
    for (i, (peer, delta)) in [(2u8, 1), (2, 2), (2, 3), (3, 4)].into_iter().enumerate() {
        s.peer = U::from(peer);
        s.t4 = U::from(now + delta);
        let obs = b.event(s, now + (i as u64 + 1) * 16 * Q32, 4, SETTLE);
        assert_eq!(obs.last().unwrap().state, if i == 3 { SYNC } else { FREQ });
    }
    let last = now + 64 * Q32;
    for age in [127, 128, 129] {
        let obs = b.event(s, last + age * Q32, 4, SETTLE);
        assert_eq!(obs.last().unwrap().synced, age < 128, "age {age}");
    }
    s.t4 = U::from(last + 130 * Q32);
    assert!(b.event(s, last + 130 * Q32, 4, SETTLE).last().unwrap().synced);
}

#[test]
fn rfc5905_s7_3_only_clock_corrections_advance_the_reference_time() {
    let mut b = bench_profile::<true, true>();
    b.cycle();
    let start = 100 * Q32 + Q32 - 1;
    let first = Selected { t4: U::from(start), ..sel(true, 0, 0) };
    b.event(first, start, 4, SETTLE);
    assert_eq!(b.corrected_at.get().raw(), start as u128);
    for (i, event) in [
        first,
        Selected { valid: Bit::Zero, ..first },
        Selected { t4: U::from(start + 1), ..sel(true, Q32, 0) }, // isolated spike
        Selected { t4: U::from(start + 2), ..sel(true, 1001 * Q32, 0) }, // panic
    ].into_iter().enumerate() {
        b.event(event, start + (i as u64 + 1) * Q32, 4, SETTLE);
        assert_eq!(b.corrected_at.get().raw(), start as u128, "event {i}");
    }
    let now = start + 5 * Q32;
    b.event(Selected { t4: U::from(now), ..first }, now, 4, SETTLE);
    assert_eq!(b.corrected_at.get().raw(), now as u128);
}

#[test]
fn rfc5905_s7_3_step_includes_fractional_carry_before_rounding_the_second() {
    for now in [Q32 - 1, u64::MAX] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let offset = Q32 + 1;
        let obs = b.event(sel(true, offset, 0), now, 4, SETTLE);
        assert_eq!(obs.iter().filter(|o| o.step_en).count(), 1);
        assert_eq!(b.corrected_at.get().raw() as u64, now.wrapping_add(offset));
    }
}

#[test]
fn rfc5905_s11_2_3_backward_step_restarts_t4_ordering_only_in_the_new_epoch() {
    // The local generation changes on a commanded step. Unlike a
    // natural era rollover, this permits a numerically earlier first T4.
    for now in [1000 * Q32, Q32] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let start = Selected { t4: U::from(now), ..sel(true, q32(-2.0), 0) };
        let step = b.event(start, now, 4, SETTLE);
        assert_eq!(step.iter().filter(|o| o.step_en).count(), 1);
        let stepped = now.wrapping_sub(2 * Q32);
        assert_eq!(b.corrected_at.get().raw() as u64, stepped);

        let mut push = |time: u64, event: Selected, expected: u64| {
            b.time.set(U::new(((time as u128) << 32) | 1));
            assert!(b.tx.ready().to_bool());
            b.tx.send(event);
            for _ in 0..SETTLE {
                let o = b.cycle();
                assert!(!o.step_en && o.state == FREQ);
            }
            assert_eq!(b.corrected_at.get().raw() as u64, expected);
        };
        let t4 = stepped.wrapping_add(Q32 / 4);
        let first = Selected { epoch: U::from(1u16), t4: U::from(t4), ..sel(true, 0, 0) };
        push(t4, first, t4);
        // A delayed old-generation estimate looks newer but cannot
        // trigger a panic or prevent the next true update.
        let old = Selected { t4: U::from(now + 1), ..sel(true, 2000 * Q32, 0) };
        push(t4 + 1, old, t4);
        push(t4 + 2, Selected { peer: U::from(2u8), ..first }, t4);
        push(t4 + 3, Selected { t4: U::from(t4 + 1), ..first }, t4 + 3);
    }
}

#[test]
fn servo_waits_for_the_clock_step_and_rejects_delayed_old_estimates() {
    let mut b = bench_profile::<true, true>();
    b.cycle();
    let now = 1000 * Q32;
    let start = Selected { t4: U::from(now), ..sel(true, 2 * Q32, 0) };
    let step = b.event(start, now, 4, SETTLE);
    assert_eq!(step.iter().filter(|o| o.step_en).count(), 1);
    let stale = Selected { t4: U::from(now + 1), ..sel(true, 2000 * Q32, 0) };
    let new = Selected {
        epoch: U::from(1u16),
        t4: start.t4,
        ..sel(true, q32(0.001), 0)
    };
    for pending in [stale, new] {
        let obs = b.event(pending, now, 4, SETTLE);
        assert!(obs.iter().all(|o| !o.step_en && o.state == FREQ && o.trim == 0));
    }
    b.time.set(U::new((((now + 2 * Q32) as u128) << 32) | 1));
    // Same peer/T4 as the initial event, but now in the corrected epoch.
    b.tx.send(new);
    let resumed: Vec<_> = (0..SETTLE).map(|_| b.cycle()).collect();
    assert!(resumed.iter().all(|o| !o.step_en && o.state == FREQ));
    let held = *resumed.last().unwrap();
    assert!(held.synced && signed32(held.trim) > 0);
    b.tx.send(stale);
    for _ in 0..SETTLE {
        assert_eq!(b.cycle(), held, "stale estimate triggered a panic or changed the trim");
    }
}

#[test]
fn valid_zero_changes_nothing() {
    let mut b = bench();
    b.cycle();
    for k in 0..5 {
        let obs = b.event(sel(false, q32(-3.0), 0), (k + 1) * 100 * Q32, 6, 10);
        assert!(obs
            .iter()
            .all(|o| !o.step_en && o.state == NSET && o.trim == 0));
    }
    // Then synchronise and lose the updates: the frequency holds, no step.
    let mut now = 1000 * Q32;
    for off in [0.004, 0.002, 0.001, 0.0005, 0.0002, 0.0001] {
        b.event(sel(true, q32(off), q32(1e-4)), now, 4, SETTLE);
        now += 16 * Q32;
    }
    b.set_now(now);
    b.cycle();
    let held = b.cycle();
    assert_eq!(held.state, SYNC);
    for k in 0..20 {
        let obs = b.event(sel(false, q32(10.0), 0), now + k * 50 * Q32, 4, 5);
        for o in obs {
            assert!(!o.step_en);
            assert_eq!(o.trim, held.trim, "holdover keeps the frequency");
            assert_eq!(o.state, SYNC);
        }
    }
    // Eight poll intervals without an accepted update: not synced any more.
    b.set_now(now + 20 * 50 * Q32);
    b.cycle();
    assert!(!b.cycle().synced);
}

#[test]
fn saturation_and_anti_windup() {
    // A clock running 800 ppm slow (beyond the 500 ppm range): the offset
    // grows at 300 ppm even at full trim. The trim stays clamped, never a
    // step, and the integrator does not run away.
    let mut b = bench();
    b.cycle();
    let mut now = 5000 * Q32;
    let mut x = 0.0f64; // upstream - local, seconds
    let mut last = Obs {
        trim: 0,
        step: 0,
        step_en: false,
        state: 0,
        synced: false,
    };
    for k in 0..200 {
        let obs = b.event(sel(true, q32(x), q32(1e-4)), now, 4, SETTLE);
        for o in &obs {
            assert!(!o.step_en, "event {k}");
            assert!(signed32(o.trim).abs() <= MAXTRIM as i64);
        }
        last = *obs.last().unwrap();
        // 16 s at (800 ppm - trim) of drift, trim held for the interval.
        let rate = 800e-6 - signed32(last.trim) as f64 * 1e8 / 2f64.powi(64);
        x = (x + rate * 16.0).min(0.1);
        now += 16 * Q32;
    }
    assert_eq!(signed32(last.trim), MAXTRIM as i64, "full positive trim");
    assert_eq!(MAXTRIM as u128, CLK_MAXTRIM);
    // After the slew expires, the trim is the integrator alone, still within
    // range.
    b.set_now(now + 17 * Q32);
    b.cycle();
    let o = b.cycle();
    assert!(signed32(o.trim).abs() <= MAXTRIM as i64);
}

#[test]
fn spike_is_ignored_once() {
    let mut b = bench();
    b.cycle();
    let mut now = 1000 * Q32;
    for off in [0.0004, 0.0002, 0.0001, 0.00005, 0.00002] {
        b.event(sel(true, q32(off), q32(1e-4)), now, 6, SETTLE);
        now += 64 * Q32;
    }
    let before = b.event(sel(true, q32(0.00001), q32(1e-4)), now, 6, SETTLE);
    let before = *before.last().unwrap();
    assert_eq!(before.state, SYNC);
    now += 64 * Q32;
    // The outputs just before the spike (the slew has expired by now).
    b.set_now(now);
    b.cycle();
    let before = b.cycle();
    // +2 ms spike: ignored, state SPIK, trim unchanged.
    let obs = b.event(sel(true, q32(0.002), q32(1e-4)), now, 6, SETTLE);
    // Offered in cycle 0, popped in cycle 1 (the channel register): the
    // state shows SPIK from cycle 2; the trim never moves.
    assert!(obs.iter().all(|o| o.trim == before.trim && !o.step_en));
    for o in &obs[2..] {
        assert_eq!(o.state, SPIK);
        assert!(o.synced);
    }
    now += 64 * Q32;
    // Next normal update: SYNC again.
    let o = *b
        .event(sel(true, q32(-0.00001), q32(1e-4)), now, 6, SETTLE)
        .last()
        .unwrap();
    assert_eq!(o.state, SYNC);
    now += 64 * Q32;
    // Panic: never followed.
    let o = *b
        .event(sel(true, q32(-2000.0), 0), now, 6, SETTLE)
        .last()
        .unwrap();
    assert_eq!(o.state, PANIC);
    assert!(!o.synced);
}

#[test]
fn rfc5905_s11_3_locked_spike_gate_preserves_the_reference_until_a_fresh_update() {
    // Board policy augments the discipline state machine with a strict
    // max(1 ms, 3*jitter) gate. Exercise the transition between the two
    // bounds and large jitter values that would overflow a narrow product.
    const FLOOR: u64 = 4_294_967;
    for jitter in [
        0,
        FLOOR / 3,
        FLOOR / 3 + 1,
        1 << 23,
        (1 << 31) - 1,
        1 << 31,
        u64::MAX,
    ] {
        let gate = jitter.saturating_mul(3).max(FLOOR);
        let edge = gate.min(STEPT_Q - 1);
        for magnitude in [edge - 1, edge, edge + 1] {
            for offset in [magnitude, magnitude.wrapping_neg()] {
                let mut b = bench_profile::<true, true>();
                b.cycle();
                for i in 1..=5 {
                    let t = i * 16 * Q32;
                    b.event(
                        Selected {
                            t4: U::from(t),
                            ..sel(true, 0, 0)
                        },
                        t,
                        4,
                        SETTLE,
                    );
                }
                assert_eq!(b.cycle().state, SYNC);
                let t = 96 * Q32;
                let sample = Selected {
                    t4: U::from(t),
                    ..sel(true, offset, jitter)
                };
                let obs = b.event(sample, t, 4, SETTLE);
                assert!(obs.iter().all(|o| !o.step_en));
                let result = *obs.last().unwrap();
                let rejected = magnitude > gate;
                assert_eq!(result.state, if rejected { SPIK } else { SYNC });
                assert!(result.synced);
                assert_eq!(
                    b.corrected_at.get().raw() as u64,
                    if rejected { 80 * Q32 } else { t }
                );
                if rejected {
                    assert_eq!(result.trim, 0);
                    // Repeating the spike via a different peer must not
                    // masquerade as confirmation in the SPIK state.
                    let replay = Selected {
                        peer: U::from(1u8),
                        ..sample
                    };
                    assert!(b
                        .event(replay, t + Q32, 4, SETTLE)
                        .iter()
                        .all(|&o| o == result));
                    assert_eq!(b.corrected_at.get().raw() as u64, 80 * Q32);
                    let next = t + 16 * Q32;
                    let fresh = Selected {
                        t4: U::from(next),
                        ..sel(true, 0, jitter)
                    };
                    let recovered = b.event(fresh, next, 4, SETTLE);
                    let last = recovered.last().unwrap();
                    assert_eq!((last.state, last.synced, last.trim), (SYNC, true, 0));
                    assert_eq!(b.corrected_at.get().raw() as u64, next);
                } else {
                    assert_eq!(signed32(result.trim).signum(), (offset as i64).signum());
                }
            }
        }
    }
}

#[test]
fn repeated_millisecond_spikes_preserve_lock_until_holdover_expires() {
    for sign in [-1.0, 1.0] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        for i in 1..=5 {
            let t = i * 64 * Q32;
            b.event(
                Selected { t4: U::from(t), ..sel(true, 0, 0) },
                t, 6, SETTLE,
            );
        }
        assert_eq!(b.cycle().state, SYNC);
        let mut last_correction = 320 * Q32;
        for i in 1..=12 {
            let t = (320 + i * 16) * Q32;
            let sample = Selected {
                t4: U::from(t),
                peer: U::from((i % 4) as u8),
                ..sel(true, q32(sign * 0.00151), q32(0.00038))
            };
            let obs = b.event(sample, t, 6, SETTLE);
            assert!(obs.iter().all(|o| o.synced && !o.step_en), "event {i}");
            if i % 2 == 0 {
                last_correction = t;
                assert_eq!(obs.last().unwrap().state, SYNC);
            } else {
                assert_eq!(obs.last().unwrap().state, SPIK);
            }
            assert_eq!(b.corrected_at.get().raw() as u64, last_correction);
        }
        let t = last_correction + 16 * Q32;
        b.event(
            Selected {
                t4: U::from(t),
                ..sel(true, q32(sign * 0.00151), q32(0.00038))
            },
            t, 6, SETTLE,
        );
        b.set_now(last_correction + 511 * Q32);
        b.cycle();
        assert!(b.cycle().synced);
        b.set_now(last_correction + 512 * Q32);
        b.cycle();
        assert!(!b.cycle().synced);
        let t = last_correction + 513 * Q32;
        let recovered = b.event(
            Selected { t4: U::from(t), ..sel(true, 0, 0) },
            t, 6, SETTLE,
        );
        assert!(recovered.last().unwrap().synced);
        let t = t + 16 * Q32;
        b.event(
            Selected { t4: U::from(t), ..sel(true, q32(sign * 0.00151), 0) },
            t, 6, SETTLE,
        );
        let t = t + 16 * Q32;
        let large = b.event(
            Selected { t4: U::from(t), ..sel(true, q32(sign * 0.2), 0) },
            t, 6, SETTLE,
        );
        assert!(!large.last().unwrap().synced);
    }
}

#[test]
fn rfc5905_s11_3_slew_and_holdover_expire_at_separate_poll_boundaries() {
    // The local servo clamps its input to exponents 4..10. With no
    // integral on the first update the trim must fall back to exactly
    // zero after one poll. The lock indication lasts eight polls.
    for poll in 0..=u8::MAX {
        let period = Q32 << poll.clamp(4, 10);
        let start = 0u64.wrapping_sub(period / 2);
        let offset = if poll % 2 == 0 {
            q32(0.001)
        } else {
            q32(-0.001)
        };
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let sample = Selected {
            t4: U::from(start),
            ..sel(true, offset, 0)
        };
        let initial = b.event(sample, start, poll, SETTLE);
        let trim = initial.last().unwrap().trim;
        assert_ne!(trim, 0);
        for (age, expected, synced) in [
            (period - 1, trim, true),
            (period, 0, true),
            (8 * period - 1, 0, true),
            (8 * period, 0, false),
            (8 * period + 1, 0, false),
        ] {
            b.set_now(start.wrapping_add(age));
            b.cycle();
            let o = b.cycle();
            assert_eq!(
                (o.trim, o.synced, o.step_en),
                (expected, synced, false),
                "poll {poll}, age {age}"
            );
            assert_eq!(b.corrected_at.get().raw() as u64, start);
        }
        let next = start.wrapping_add(9 * period);
        let fresh = Selected {
            t4: U::from(next),
            ..sel(true, 0, 0)
        };
        let resumed = b.event(fresh, next, poll, SETTLE);
        assert!(resumed.last().unwrap().synced);
        assert_eq!(b.corrected_at.get().raw() as u64, next);
    }
}

#[test]
fn rfc5905_s11_3_panic_threshold_after_lock_is_strict_for_both_signs() {
    // The FPGA reports PANIC and withdraws sync instead of exiting.
    // Exercise the state machine, including the Q32 tick on either side.
    let threshold = 1000 * Q32;
    for magnitude in [threshold - 1, threshold, threshold + 1] {
        for offset in [magnitude, magnitude.wrapping_neg()] {
            let mut b = bench_profile::<true, true>();
            b.cycle();
            for i in 1..=5 {
                let t = i * 16 * Q32;
                let s = Selected {
                    t4: U::from(t),
                    ..sel(true, 0, 0)
                };
                b.event(s, t, 4, SETTLE);
            }
            assert_eq!(b.cycle().state, SYNC);
            let t = 96 * Q32;
            let s = Selected {
                t4: U::from(t),
                ..sel(true, offset, 0)
            };
            let obs = b.event(s, t, 4, SETTLE);
            assert!(obs.iter().all(|o| !o.step_en && o.trim == 0));
            let last = obs.last().unwrap();
            assert_eq!(last.state, if magnitude > threshold { PANIC } else { SPIK });
            assert!(!last.synced);
        }
    }
}

#[test]
fn rfc5905_s11_3_watch_interval_survives_era_rollover() {
    // WATCH = 900 s. After startup this board slews a persistent large
    // offset instead of stepping. The elapsed-time counter uses Q16 units.
    let start = 0u64.wrapping_sub(450 * Q32);
    for sign in [-1i64, 1] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let first = Selected {
            t4: U::from(start),
            ..sel(true, 0, 0)
        };
        b.event(first, start, 4, SETTLE);
        for age in [16 * Q32, 900 * Q32 - (1 << 16), 900 * Q32] {
            let now = start.wrapping_add(age);
            let offset = (sign * Q32 as i64) as u64;
            let s = Selected {
                t4: U::from(now),
                ..sel(true, offset, 0)
            };
            let obs = b.event(s, now, 4, SETTLE);
            assert!(obs.iter().all(|o| !o.step_en));
            let last = obs.last().unwrap();
            assert_eq!(last.state, SPIK);
            if age < 900 * Q32 {
                assert!(obs.iter().all(|o| o.trim == 0));
            } else {
                assert_eq!(signed32(last.trim), sign * i64::from(MAXTRIM));
            }
        }
    }
}

#[test]
fn stept_boundary() {
    // |offset| == STEPT is slewed, STEPT + 1 is stepped (at start-up).
    for (off, stepped) in [
        (STEPT_Q, false),
        (STEPT_Q.wrapping_neg(), false),
        (STEPT_Q + 1, true),
        ((STEPT_Q + 1).wrapping_neg(), true),
    ] {
        let mut b = bench();
        b.cycle();
        let obs = b.event(sel(true, off, 0), 10 * Q32, 6, SETTLE);
        assert_eq!(obs.iter().any(|o| o.step_en), stepped, "{off:#x}");
    }
}

// ------------------------------------------------------------ with the clock

#[test]
fn drives_the_disciplined_clock() {
    let (tx, rx) = chan::<Selected, DefaultClock>();
    let (poll, poll_i) = signal::<U<8>, DefaultClock>();
    let (time_o, time_i) = signal::<U<96>, DefaultClock>();
    let (feedback_o, feedback_i) = signal::<U<96>, DefaultClock>();
    let (trim_o, trim_i) = signal::<U<32>, DefaultClock>();
    let (step_o, step_i) = signal::<U<96>, DefaultClock>();
    let (se_o, se_i) = signal::<Bit, DefaultClock>();
    let (st_o, st_i) = signal::<U<3>, DefaultClock>();
    let (sy_o, _sy_i) = signal::<Bit, DefaultClock>();
    let (corrected_o, _) = signal::<U<64>, DefaultClock>();
    let (stepped_o, stepped_i) = signal::<Bit, DefaultClock>();
    let s: &'static mut Servo = Box::leak(Box::default());
    let c: &'static mut DisciplinedClock = Box::leak(Box::default());
    // Both ends sample the same hardware edge. Publish the accumulator's
    // current register before polling the servo, which drives the clock.
    let time_tap = time_i.clone();
    let accumulator = c.acc;
    let feedback = async move {
        loop {
            DefaultClock::rising().await;
            feedback_o.set(accumulator.get());
        }
    };
    let mut sim = Running::new(join2(feedback, join2(
        crate::cosim::replay_run!(s, (rx, poll_i, feedback_i, chan::<U<16>, DefaultClock>().1), (trim_o, step_o, se_o, st_o, sy_o, corrected_o)),
        crate::cosim::replay_run!(c,
            (trim_i.clone(), step_i.clone(), se_i.clone()),
            (time_o, stepped_o),
        ),
    )));
    poll.set(U::<8>::from(4u8));
    let mut times: Vec<u128> = vec![];
    let mut trims: Vec<u32> = vec![];
    let mut ses: Vec<bool> = vec![];
    let mut steppeds: Vec<bool> = vec![];
    let mut states: Vec<u8> = vec![];
    macro_rules! run {
        ($n:expr) => {
            for _ in 0..$n {
                sim.cycle();
                times.push(time_tap.get().raw());
                trims.push(trim_i.get().raw() as u32);
                ses.push(se_i.get().to_bool());
                steppeds.push(stepped_i.get().to_bool());
                states.push(st_i.get().raw() as u8);
            }
        };
    }
    run!(10);
    // Start-up: the upstream is 3 913 056 000.3 s (2024) ahead of a clock
    // started at 0 (1900): beyond the signed 32.32 range, the offset word
    // wraps, and the step is modulo 2^32 s like the accumulator.
    let t_true: u128 = (3_913_056_000u128 << 64) + (3u128 << 64) / 10;
    let now = times.last().unwrap();
    let off = ((t_true.wrapping_sub(*now) & M96) >> 32) as u64;
    tx.send(sel(true, off, q32(1e-4)));
    run!(20);
    let i_se: Vec<usize> = (0..ses.len()).filter(|&i| ses[i]).collect();
    let i_st: Vec<usize> = (0..steppeds.len()).filter(|&i| steppeds[i]).collect();
    assert_eq!(i_se.len(), 1);
    assert_eq!(
        i_st,
        vec![i_se[0] + 1],
        "the clock shows the step one cycle later"
    );
    let k = i_st[0];
    let step = ((off as u128) << 32) & M96;
    assert_eq!(times[k], (times[k - 1] + INCR + step) & M96, "exact step");
    // The clock now reads the true time within the measurement latency.
    let err = (times[k] as i128 - (t_true >> 32 << 32) as i128).abs();
    assert!(err < (1i128 << 64) / 1000, "within 1 ms after the step");
    assert_eq!(states[k], FREQ);
    // Each cycle advances by INCR exactly (trim 0 in NSET/after the step).
    for j in k + 1..times.len() {
        assert_eq!(times[j] - times[j - 1], INCR);
    }
    // A +10 ms update at poll 4: the slew reaches the clock with the
    // documented latency and is applied every cycle for 3 ms of simulation.
    let n0 = trims.len();
    let off2 = q32(0.010);
    poll.set(U::<8>::from(4u8));
    tx.send(sel(true, off2, q32(1e-4)));
    run!(300_000);
    let t1 = (n0..trims.len()).find(|&i| trims[i] != 0).unwrap();
    let want = first_slew(off2, 4);
    assert_eq!(signed32(trims[t1]), want);
    // The pop cycle P is the cycle the event is offered (n0) or the next one.
    assert!(t1 - n0 == process_cycles(4) as usize || t1 - n0 == process_cycles(4) as usize + 1);
    // Trim driven in cycle t1 moves `time` from cycle t1 + 1 on.
    assert_eq!(times[t1] - times[t1 - 1], INCR);
    for j in t1 + 1..times.len() {
        assert_eq!(
            times[j] as i128 - times[j - 1] as i128,
            INCR as i128 + want as i128,
            "cycle {j}"
        );
    }
    // The second update (FREQ) is slewed, never stepped.
    assert_eq!(ses.iter().filter(|&&s| s).count(), 1);
    assert_eq!(*states.last().unwrap(), FREQ);
    println!(
        "slew {} LSB = {:.3} ppm, applied from cycle {} (event offered at {})",
        want,
        want as f64 * 1e8 / 2f64.powi(64) * 1e6,
        t1 + 1,
        n0
    );
}

#[test]
fn lowers_to_verilog() {
    let v = crate::cosim::generated("servo", Servo::verilog("servo"));
    assert!(v.contains("module servo"), "{v}");
}

#[test]
fn upstream_generations_skip_intermediate_steps_and_deduplicate_only_current_t4() {
    for epoch in [2u16, 4, 256, 0x4000, 0x7fff, 0x8000, 0xffff] {
        let mut b = bench_profile::<true, true>();
        b.cycle();
        let now = 1000 * Q32;
        let start = Selected { t4: U::from(now), ..sel(true, 2 * Q32, 0) };
        let trace = b.event(start, now, 4, SETTLE);
        assert_eq!(trace.iter().filter(|o| o.step_en).count(), 1);
        let mut expected = now + 2 * Q32;
        for (i, tag) in [0, epoch, epoch].into_iter().enumerate() {
            let time = now + (3 + i as u64) * Q32;
            b.time.set(U::new(((time as u128) << 32) | u128::from(epoch)));
            assert!(b.tx.ready().to_bool());
            b.tx.send(Selected {
                epoch: U::from(tag),
                t4: U::from(if i == 0 { time } else { now }),
                ..sel(true, if i == 0 { 2000 * Q32 } else { 0 }, 0)
            });
            for _ in 0..SETTLE {
                let o = b.cycle();
                assert!(!o.step_en && o.state == FREQ);
            }
            if epoch < 0x8000 && i == 1 { expected = time; }
            assert_eq!(b.corrected_at.get().raw() as u64, expected, "epoch {epoch}, i={i}");
        }
    }
}

fn measured(now: u64, epoch: u16, offset: i64) -> Selected {
    Selected {
        epoch: U::from(epoch),
        t4: U::from(now),
        ..sel(true, offset as u64, Q32)
    }
}

#[test]
fn epoch_change_aborts_the_servo_at_every_busy_cycle() {
    for poll in [4u8, 10] {
        let duration = process_cycles(poll);
        for at in 1..duration {
            let mut b = bench_profile::<true, true>();
            let now = 1000 * Q32;
            b.cycle();
            b.event(measured(now, 0, 0), now, poll, SETTLE);
            let start = now + (Q32 << poll);
            // The input is popped one cycle after send.
            b.event(measured(start, 0, 1 << 21), start, poll, (at + 1) as usize);
            let new_time = start - Q32;
            b.time.set(U::new(((new_time as u128) << 32) | 4));
            for _ in 0..SETTLE {
                let out = b.cycle();
                assert_eq!((out.trim, out.synced, out.step_en), (0, false, false), "{poll} {at}");
            }
            // A new epoch accepts a lower T4. No integral may span the step.
            b.tx.send(measured(new_time, 4, -(1 << 21)));
            let recovered = (0..SETTLE).map(|_| b.cycle()).last().unwrap();
            let phase = (((1u64 << 21) * u64::from(CQ)) >> CS) >> (poll + 1);
            assert!(recovered.synced);
            assert_eq!(signed32(recovered.trim), -(phase as i64));
        }
    }
}

#[test]
fn leap_on_fin2_never_publishes_the_provisional_trim() {
    for command in [1, process_cycles(4) - 2, process_cycles(4) - 1, process_cycles(4)] {
        let mut b = bench_profile::<true, true>();
        let now = 1000 * Q32;
        b.cycle();
        b.event(measured(now, 0, 0), now, 4, SETTLE);
        let start = now + 16 * Q32;
        let offset = 1 << 21;
        b.event(measured(start, 0, offset), start, 4, (command + 1) as usize);
        b.leaps.send(U::from(0u16));
        b.cycle(); // LI command. The registered notification arrives next cycle.
        let expected = if command == process_cycles(4) {
            (((offset as u64 * u64::from(CQ)) >> CS) >> 5) as u32
        } else {
            0
        };
        for i in 0..10 {
            let out = b.cycle();
            assert_eq!((out.trim, out.synced, out.step_en), (expected, false, false), "{command} {i}");
            if i == 2 {
                b.tx.send(measured(start + Q32, 0, 1 << 24));
            }
        }
        assert_eq!(b.corrected_at.get().raw(), start as u128);
        b.time.set(U::new((((start + Q32) as u128) << 32) | 1));
        b.tx.send(measured(start + Q32, 1, 0));
        for _ in 0..SETTLE {
            let out = b.cycle();
            assert_eq!(out.trim, expected);
        }
        assert!(b.o_synced.get().to_bool());
    }
}

#[test]
fn acquisition_waits_for_a_correction_in_the_new_generation() {
    for offset in [-(Q32 as i64), Q32 as i64] {
        let mut b = bench_profile::<true, true>();
        let now = 1000 * Q32;
        b.cycle();
        let initial = b.event(measured(now, 0, offset), now, 4, SETTLE);
        assert_eq!(initial.iter().filter(|o| o.step_en).count(), 1);
        assert!(initial.iter().all(|o| !o.synced));
        let next = now.wrapping_add_signed(offset);
        b.time.set(U::new(((next as u128) << 32) | 1));
        b.tx.send(measured(next, 0, 0));
        for _ in 0..SETTLE {
            let o = b.cycle();
            assert!(!o.synced && !o.step_en);
        }
        b.tx.send(measured(next, 1, 0));
        for _ in 0..SETTLE {
            assert!(!b.cycle().step_en);
        }
        assert!(b.o_synced.get().to_bool());
    }
}
