// SPDX-License-Identifier: Apache-2.0
//! Closed loop at the two Selected ports of ClientSync. One update per
//! 16 or 64 seconds of reference time. No changes to the production RTL.
use ntp_fpga::{
    clock::{MaskedPipelinedClock, CLK_HZ, INCR, MAXTRIM},
    config::{BoardFrance, ConfigSet},
    ntp_types::Selected,
    servo::{ServoOf, SPIK, SPKMIN_Q, STEPT_Q, SYNC},
    sync_state::SyncStateOf,
};
use std::fmt::Write;
use txhdl::{
    comp::{chan, join2, signal, tie, DefaultClock, Running, Unit},
    types::{Bit, U},
};

const HZ: u128 = CLK_HZ / 4;
const Q32: i64 = 1 << 32;
const P: u8 = BoardFrance::POLL_LOG2;

// With simultaneous edges, SYNC sees the snapshot 21 SYS edges earlier.
// A command reaches the clock after 9 SYS edges, then a 2-edge trim pipe.
// Account for the 32-edge loop as eight SYNC cycles.
#[derive(Default)]
struct Clock {
    acc: u128,
    ticks: u128,
    delay: [i32; 8],
}
impl Clock {
    fn next(&mut self, trim: i32) {
        assert!(trim.unsigned_abs() as u128 <= MAXTRIM);
        let old = self.delay[0];
        self.delay.rotate_left(1);
        self.delay[7] = trim;
        self.advance(old, 1);
    }
    fn advance(&mut self, trim: i32, n: u128) {
        self.acc += n * 4 * (INCR as i128 + trim as i128) as u128;
        self.ticks += n;
        assert!(self.acc < 1 << 96);
    }
    fn time(&self) -> u64 {
        (self.acc >> 32) as u64
    }
    fn skip(&mut self, to: u128, corrected: u64) {
        // Trim may change between samples only at a poll expiration.
        // Never skip the expiration, including the servo's 16-bit flooring
        // and the registered one-cycle lag of sx. All other skipped values
        // are settled for at least 16 cycles before any new event.
        assert!(self.delay.iter().all(|t| *t == self.delay[0]));
        let dt = (INCR as i128 + self.delay[0] as i128) as u128 * 4;
        let mut n = to - self.ticks;
        let expiry = (((corrected >> 16) as u128) + (1 << (P + 16))) << 48;
        if self.acc < expiry {
            n = n.min((expiry - self.acc).div_ceil(dt));
        }
        self.advance(self.delay[0], n);
    }
}

#[test]
fn accelerated_clock_matches_masked_clock() {
    let (tr, ti) = signal::<U<32>, DefaultClock>();
    let (time, obs) = signal::<U<96>, DefaultClock>();
    let mut unit = MaskedPipelinedClock::default();
    let mut sim = Running::new(unit.run(
        (ti, tie(U::new(0)), tie(Bit::Zero)),
        (time, signal::<Bit, DefaultClock>().0),
    ));
    let mut c = Clock::default();
    let mut trims = vec![0i32; 30];
    let mut rng = 7u32;
    for k in 0..1024 {
        rng = rng.wrapping_mul(1664525).wrapping_add(1013904223);
        let t = match k % 4 {
            0 => MAXTRIM as i32,
            1 => -(MAXTRIM as i32),
            2 => 0,
            _ => (rng % (2 * MAXTRIM as u32)) as i32 - MAXTRIM as i32,
        };
        for j in 0..4 {
            trims.push(t);
            tr.set(U::from(trims[4 * k + j] as u32));
            sim.cycle();
            if j == 0 {
                assert_eq!(obs.get().raw(), c.acc);
            }
        }
        c.next(t);
    }
}

#[derive(Clone, Copy, Debug)]
struct Point {
    elapsed: i64,
    error: i64,
    trim: i32,
    state: u8,
    ok: bool,
    li: u8,
    stratum: u8,
    disp: u32,
}

fn closed_loop(gap: i64, bias: i64) -> Vec<Point> {
    let (sv, svi) = chan::<Selected, DefaultClock>();
    let (ss, ssi) = chan::<Selected, DefaultClock>();
    let (time, ti) = signal::<U<96>, DefaultClock>();
    let (tr, trim) = signal::<U<32>, DefaultClock>();
    let (se, step) = signal::<Bit, DefaultClock>();
    let (st, st_obs) = signal::<U<3>, DefaultClock>();
    let (sy, lock) = signal::<Bit, DefaultClock>();
    let (ct, corrected) = signal::<U<64>, DefaultClock>();
    let (ok, synced) = signal::<Bit, DefaultClock>();
    let (strat, stratum) = signal::<U<8>, DefaultClock>();
    let (ds, disp) = signal::<U<32>, DefaultClock>();
    let (lp, leap) = signal::<U<2>, DefaultClock>();
    let mut servo = ServoOf::<true, true>::default();
    let mut state = SyncStateOf::<true>::default();
    let mut sim = Running::new(join2(
        servo.run(
            (
                svi,
                tie(U::from(P)),
                ti.clone(),
                chan::<U<16>, DefaultClock>().1,
            ),
            (tr, signal::<U<96>, DefaultClock>().0, se, st, sy, ct),
        ),
        state.run(
            (
                ssi,
                ti,
                lock,
                corrected.clone(),
                tie(U::from(BoardFrance::PRECISION_LOG2 as u8)),
                tie(U::from(1u32)),
                tie(U::from(2u32)),
                tie(U::from(3u32)),
                tie(U::from(4u32)),
            ),
            (
                ok,
                strat,
                signal::<U<32>, DefaultClock>().0,
                signal::<U<64>, DefaultClock>().0,
                signal::<U<32>, DefaultClock>().0,
                ds,
                lp,
                signal::<U<32>, DefaultClock>().0,
                signal::<U<2>, DefaultClock>().0,
            ),
        ),
    ));
    let mut c = Clock {
        acc: 4096 << 64,
        ..Clock::default()
    };
    let mut cycle = |clock: &mut Clock| {
        time.set(U::new(clock.acc & !65535u128));
        sim.cycle();
        assert!(!step.get().to_bool());
        clock.next(trim.get().raw() as i32);
    };
    for _ in 0..16 {
        cycle(&mut c);
    }
    let base = c.ticks;
    let mut reference = 0;
    let mut trace = Vec::new();
    for index in -8..=(8192 / gap) {
        let target = base + (index + 8) as u128 * gap as u128 * HZ;
        while c.ticks < target {
            if target - c.ticks > 64 {
                c.skip(target - 32, corrected.get().raw() as u64);
            }
            for _ in 0..32.min(target - c.ticks) {
                cycle(&mut c);
            }
        }
        if index == 0 {
            reference = c.time() as i64 + bias;
        }
        let error = if index < 0 {
            0
        } else {
            reference + index * gap * Q32 - c.time() as i64
        };
        let sample = Selected {
            stratum: U::from(1u8),
            valid: Bit::One,
            t4: U::from(c.time()),
            offset: U::from(error as u64),
            jitter: U::from(429497u64),
            ..Default::default()
        };
        assert!(sv.ready().to_bool() && ss.ready().to_bool());
        sv.send(sample);
        ss.send(sample);
        for _ in 0..96 {
            cycle(&mut c);
        }
        let point = Point {
            elapsed: index * gap,
            error,
            trim: trim.get().raw() as i32,
            state: st_obs.get().raw() as u8,
            ok: synced.get().to_bool(),
            li: leap.get().raw() as u8,
            stratum: stratum.get().raw() as u8,
            disp: disp.get().raw() as u32,
        };
        if index == -1 {
            assert!(point.ok && point.state == SYNC && point.trim == 0);
        }
        if index >= 0 {
            assert_eq!(
                (point.li, point.stratum),
                if point.ok { (0, 2) } else { (3, 16) }
            );
            if point.ok {
                assert!((point.disp as u64) << 16 >= error.unsigned_abs());
            }
            trace.push(point);
        }
    }
    trace
}

#[test]
fn post_lock_phase() {
    assert_eq!(P, 6);
    let mut summary = String::from(concat!(
        "cadence_s,initial_q32,first_trim_s,first_sync_s,error_at_sync_q32,",
        "disp16_at_sync,opposite_peak_s,opposite_peak_q32,under_1ms_s,peak_abs_trim,final_q32\n"
    ));
    let mut log = String::from(
        "cadence_s,initial_q32,elapsed_s,offset_q32,trim,state,synced,li,stratum,disp16\n",
    );
    for gap in [16, 64] {
        for abs in [STEPT_Q as i64, STEPT_Q as i64 + 1, Q32] {
            for sign in [1, -1] {
                let bias = abs * sign;
                let rows = closed_loop(gap, bias);
                let first = rows.iter().find(|r| r.trim != 0).unwrap();
                let open = rows.iter().find(|r| r.ok).unwrap();
                let quiet = rows[1 + rows
                    .iter()
                    .rposition(|r| r.error.unsigned_abs() > SPKMIN_Q)
                    .unwrap()]
                .elapsed;
                let opposite = rows.iter().min_by_key(|r| r.error * sign).unwrap();
                let peak = rows.iter().map(|r| r.trim.unsigned_abs()).max().unwrap();
                assert_eq!(rows[0].state, SPIK);
                assert_eq!(rows[0].ok, abs == STEPT_Q as i64);
                assert_eq!(rows[0].trim, 0);
                assert!(rows
                    .iter()
                    .filter(|r| r.elapsed >= open.elapsed)
                    .all(|r| r.ok));
                assert_eq!(peak as u128, MAXTRIM);
                assert!(opposite.error * sign < 0);
                if abs == Q32 {
                    assert_eq!(first.elapsed, 896);
                    assert_eq!(first.trim as i64, MAXTRIM as i64 * sign);
                    assert!(rows
                        .iter()
                        .filter(|r| r.elapsed < open.elapsed)
                        .all(|r| r.state == SPIK && r.error.unsigned_abs() > STEPT_Q));
                    assert_eq!(open.state, SYNC);
                    assert!((SPKMIN_Q + 1..=STEPT_Q).contains(&open.error.unsigned_abs()));
                }
                writeln!(
                    summary,
                    "{gap},{bias},{},{},{},{},{},{},{quiet},{peak},{}",
                    first.elapsed,
                    open.elapsed,
                    open.error,
                    open.disp,
                    opposite.elapsed,
                    opposite.error,
                    rows.last().unwrap().error
                )
                .unwrap();
                for r in rows.iter().filter(|r| {
                    r.elapsed == 0
                        || (first.elapsed - gap..=quiet + gap).contains(&r.elapsed)
                        || r.elapsed == 8192
                }) {
                    writeln!(
                        log,
                        "{gap},{bias},{},{},{},{},{},{},{},{}",
                        r.elapsed,
                        r.error,
                        r.trim,
                        r.state,
                        u8::from(r.ok),
                        r.li,
                        r.stratum,
                        r.disp
                    )
                    .unwrap();
                }
            }
        }
    }
    std::fs::write("slew.csv", summary).unwrap();
    std::fs::write("events.csv", log).unwrap();
}
