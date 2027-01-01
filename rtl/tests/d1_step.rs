// SPDX-License-Identifier: Apache-2.0
//! Closed phase loop at the Sample and time ports of tagged ClientSync.
//! Advance at nominal frequency. With identical offsets, the expected
//! correction is exactly one second and trim must remain zero throughout.
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::{
    client_sync::ClientSync,
    config::{BoardFrance, ConfigSet},
    ntp_types::{PollMiss, Sample},
};
use std::fmt::Write;
use txhdl::{
    comp::{chan, signal, tie, DefaultClock, Unit},
    types::{Bit, U},
};

const NS: i64 = 1_000_000_000;
const TICK: i64 = 40;
const GAP: i64 = 16 * NS;
const SETTLE: i64 = ntp_fpga::clock_filter::MAX_EVENT_CYCLES as i64
    + ntp_fpga::selection::MAX_EVENT_CYCLES as i64
    + 192;
const Q32: i64 = 1 << 32;
const SECOND: i128 = 1 << 64;
const ORIGIN: i128 = 3_970_000_000 * SECOND;

#[derive(Clone, Copy, PartialEq, Debug)]
enum Plan {
    Four,
    StaggeredDelays,
    Three,
    OneShifted,
    GradualReturn,
}

impl Plan {
    fn mask(self, after: Option<u32>) -> u8 {
        match (self, after) {
            (Self::Three, _) => 7,
            // After the step let one, then two, then three sources reply.
            // Five polls per intermediate stage fill at least four entries.
            (Self::GradualReturn, Some(0..=19)) => 1,
            (Self::GradualReturn, Some(20..=39)) => 3,
            (Self::GradualReturn, Some(_)) => 7,
            _ => 15,
        }
    }
}

fn show(value: Option<i64>) -> String {
    value.map_or_else(String::new, |v| v.to_string())
}

fn counts(n: [u8; 4]) -> String {
    format!("{}/{}/{}/{}", n[0], n[1], n[2], n[3])
}

fn exercise(report: &mut String, plan: Plan, sign: i64) {
    let (time, now) = signal::<U<96>, DefaultClock>();
    let (sample, samples) = chan::<Sample, DefaultClock>();
    let (miss, misses) = chan::<PollMiss, DefaultClock>();
    let (ok, synced) = signal();
    let (st, stratum) = signal();
    let (rd, dispersion) = signal();
    let (rt, _reference_time) = signal::<U<64>, DefaultClock>();
    let (tr, trim) = signal();
    let (delta, step) = signal();
    let (en, pulse) = signal();
    let mut dut = ClientSync::<BoardFrance, true>::default();
    let mut sim = cosim::Running::new(cosim::replay_run!(
        dut,
        (
            now,
            tie(U::from(BoardFrance::PRECISION_LOG2 as u8)),
            tie(U::from(BoardFrance::POLL_LOG2)),
            samples,
            misses,
        ),
        (
            ok,
            st,
            signal().0,
            signal().0,
            rt,
            signal().0,
            rd,
            tr,
            delta,
            en,
        ),
    ));
    let mut epoch = 0u16;
    let mut phase = 0i128;
    let mut pending = 0i128;
    let mut post_slots = 0;
    let mut shifted = [0u8; 4];
    let mut fresh = [0u8; 4];
    let mut first_loss = None;
    let mut last_loss = None;
    let mut command = None;
    let mut at_command = None;
    let mut feedback = None;
    let mut at_feedback = None;
    let mut resumed = None;
    let mut relapse = Vec::new();
    let mut dispersion_at_resume = None;
    let mut at_resume = None;
    let mut peak_trim = 0;
    let mut previous = false;
    let mut before = 0;
    let mut after = 0;
    // Eight complete polls before the change. Allow 1 280 s to observe
    // a missing command. After a step, observe at least eight polls with
    // three or more replying sources, even in the gradual return scenario.
    for slot in -32i64.. {
        if command.is_none() && slot > 80 {
            break;
        }
        let limit = match plan {
            Plan::GradualReturn => 72,
            Plan::StaggeredDelays => 4 * (20 + 16),
            _ => 32,
        };
        if post_slots >= limit {
            break;
        }
        let start = slot * GAP;
        let peer = slot.rem_euclid(4) as u8;
        if slot == 0 {
            before = stratum.get().raw();
            assert!(previous && before == 2);
        }
        // Cover the tagged filter, selection, servo, step feedback and
        // status around each input, plus expiry of the selection grace.
        for window in [0, NS / 10] {
            if window != 0 && (slot < 0 || !previous) {
                continue;
            }
            for edge in -32..SETTLE {
                let t = start + window + edge * TICK;
                if feedback == Some(t) {
                    epoch += 1;
                    phase += pending;
                }
                let local = ORIGIN + (t as i128 * SECOND).div_euclid(NS as i128) + phase;
                time.set(U::new((local as u128 & !0xffff) | epoch as u128));
                if window == 0 && edge == 0 {
                    let mask = plan.mask((epoch > 0).then_some(post_slots));
                    if epoch > 0 {
                        post_slots += 1;
                    }
                    if mask & (1 << peer) != 0 {
                        let changed = slot >= 0 && (plan != Plan::OneShifted || peer == 0);
                        let reference = if changed { sign * Q32 } else { 0 };
                        let offset = reference - (phase >> 32) as i64;
                        // Twenty rounds with minimum delay every eight polls,
                        // displaced by two polls per peer. Then fixed delays.
                        let n = fresh[peer as usize];
                        let delay = if plan == Plan::StaggeredDelays && epoch > 0 && n < 20 {
                            let rank = (n + 8 - 2 * peer) % 8;
                            (10 + rank as u64) * Q32 as u64 / 2000
                        } else {
                            (5 + peer as u64) * Q32 as u64 / 1000
                        };
                        assert!(sample.ready().to_bool());
                        sample.send(Sample {
                            epoch: U::from(epoch),
                            peer: U::from(peer),
                            t4: U::from((local >> 32) as u64),
                            offset: U::from(offset as u64),
                            delay: U::from(delay),
                            disp: U::from(512 + (64_425 * delay).div_ceil(Q32 as u64)),
                            stratum: U::from(1u8),
                            ref_id: U::from(u32::from_be_bytes([b'G', b'P', b'S', b'0' + peer])),
                            root_disp: U::from(1u32),
                            ..Sample::default()
                        });
                        if epoch > 0 {
                            fresh[peer as usize] += 1;
                        } else if changed {
                            shifted[peer as usize] += 1;
                        }
                    } else {
                        assert!(miss.ready().to_bool());
                        miss.send(PollMiss {
                            epoch: U::from(epoch),
                            peer: U::from(peer),
                            demobilize: Bit::Zero,
                        });
                    }
                }
                sim.cycle();
                let lock = synced.get().to_bool();
                let level = stratum.get().raw();
                peak_trim = peak_trim.max((trim.get().raw() as i32).unsigned_abs());
                if t >= 0 {
                    assert_eq!(level, if lock { 2 } else { 16 });
                    if resumed.is_some() && lock != previous {
                        relapse.push((t, lock));
                    } else if !lock && previous {
                        first_loss.get_or_insert(t);
                        last_loss = Some(t);
                    }
                }
                if pulse.get().to_bool() {
                    assert!(t >= 0 && command.is_none(), "unexpected phase step at {t}");
                    assert_ne!(plan, Plan::OneShifted);
                    assert!(shifted.iter().filter(|n| **n > 0).count() >= 3);
                    command = Some(t);
                    at_command = Some(level as i64);
                    feedback = Some(t + 8 * TICK);
                    pending = ((step.get().raw() << 32) as i128) >> 32;
                }
                if feedback == Some(t) {
                    at_feedback = Some(level as i64);
                }
                if command.is_some() && lock {
                    // With fewer than four fresh samples the empty filter
                    // entries alone exceed the distance limit of 1.5 s.
                    assert!(
                        epoch == 1 && fresh.iter().filter(|n| **n >= 4).count() >= 3,
                        "early publication {plan:?} at {t} with {fresh:?}"
                    );
                    if plan == Plan::StaggeredDelays && resumed.is_none() {
                        assert!(post_slots <= 4 * 8, "published at {t} with {fresh:?}");
                    }
                    if resumed.is_none() {
                        resumed = Some(t);
                        at_resume = Some(fresh);
                        dispersion_at_resume = Some(dispersion.get().raw() as i64);
                    }
                }
                previous = lock;
                after = level;
            }
        }
        assert!(feedback.is_none() || epoch == 1);
    }
    // The varying delays put two accepted corrections only 120 ns
    // inside the eight-poll deadline. Neither sign may lose lock here.
    assert!(relapse.is_empty(), "{plan:?} {sign}: {relapse:?}");
    let lead = command.zip(last_loss).map(|(c, l)| c - l);
    let elapsed = resumed.zip(feedback).map(|(r, f)| r - f);
    let command_q32 = command.map(|_| (pending >> 32) as i64);
    let error = command_q32.map(|value| sign * Q32 - value);
    writeln!(
        report,
        "{plan:?},{sign},{before},{},{},{},{},{},{},{},{},{},{},{},{},{},{},{after},{peak_trim},{},{}",
        show(first_loss),
        show(last_loss),
        show(lead),
        show(command),
        show(at_command),
        counts(shifted),
        show(command_q32),
        show(feedback),
        show(at_feedback),
        show(error),
        show(resumed),
        show(elapsed),
        at_resume.map(counts).unwrap_or_default(),
        show(dispersion_at_resume),
        show(relapse.first().map(|p|p.0)),
        show(relapse.get(1).map(|p|p.0))
    )
    .unwrap();
    if plan == Plan::OneShifted {
        assert!(command.is_none() && first_loss.is_none());
    } else {
        assert!(
            command.is_some_and(|t| t < 900 * NS),
            "no early step in {plan:?}"
        );
        assert!(lead.is_some_and(|dt| dt > 0));
        assert_eq!((at_command, at_feedback), (Some(16), Some(16)));
        assert_eq!(phase, sign as i128 * SECOND);
        assert!(resumed.is_some());
    }
    assert!(previous);
    assert_eq!(peak_trim, 0);
}

#[test]
fn staggered_sources() {
    assert_eq!(BoardFrance::POLL_LOG2, 6);
    let mut report = String::from(concat!(
        "case,sign,stratum_before,first_withdrawal_ns,last_withdrawal_ns,lead_ns,",
        "command_ns,stratum_at_command,shifted_counts,command_q32,feedback_ns,",
        "stratum_at_feedback,residual_q32,republish_ns,after_feedback_ns,fresh_counts,",
        "disp16_at_republish,stratum_end,peak_abs_trim,next_loss_ns,next_return_ns\n"
    ));
    for plan in [
        Plan::OneShifted,
        Plan::Four,
        Plan::StaggeredDelays,
        Plan::Three,
        Plan::GradualReturn,
    ] {
        for sign in [1, -1] {
            exercise(&mut report, plan, sign);
        }
    }
    if let Some(path) = std::env::var_os("GLAUCIDE_STEP_REPORT") {
        std::fs::write(path, report).unwrap();
    }
}
