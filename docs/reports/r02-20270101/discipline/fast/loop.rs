// SPDX-License-Identifier: Apache-2.0
//! Staggered associations in the tagged ClientSync, without the network.
//! Local time runs at a fixed rate. This measures withdrawal, re-entry and
//! first frequency command, not convergence under subsequent corrections.
use ntp_fpga::{
    client_sync::ClientSync,
    clock::MAXTRIM,
    config::{BoardFrance, ConfigSet},
    ntp_types::{PollMiss, Sample},
};
use std::fmt::Write;
use txhdl::{
    comp::{chan, signal, tie, DefaultClock, Running, Unit},
    types::{Bit, U},
};

const NS: i64 = 1_000_000_000;
const TICK: i64 = 40;
const GAP: i64 = 16 * NS;
const SETTLE: i64 = ntp_fpga::clock_filter::MAX_EVENT_CYCLES as i64
    + ntp_fpga::selection::MAX_EVENT_CYCLES as i64
    + 128;
const Q32: i64 = 1 << 32;
const SECOND: i128 = 1 << 64;
const ORIGIN: i128 = 3_970_000_000 * SECOND;

#[derive(Clone, Copy)]
enum Plan {
    Loss {
        single_slots: i64,
        silent_slots: i64,
    },
    Offset {
        responding: u8,
        shifted: u8,
        sign: i64,
    },
}

impl Plan {
    // Each event is a reply with its offset, or a timed-out poll.
    fn event(self, slot: i64, peer: u8) -> Option<i64> {
        match self {
            Self::Loss {
                single_slots,
                silent_slots,
            } => {
                if slot < 0
                    || slot >= single_slots + silent_slots
                    || (slot < single_slots && peer != 0)
                {
                    Some(0)
                } else {
                    None
                }
            }
            Self::Offset {
                responding,
                shifted,
                sign,
            } => {
                let bit = 1u8 << peer;
                (responding & bit != 0).then_some(if slot >= 0 && shifted & bit != 0 {
                    sign * Q32
                } else {
                    0
                })
            }
        }
    }
}

fn show(value: Option<i64>) -> String {
    value.map_or_else(String::new, |v| v.to_string())
}

fn exercise(report: &mut String, plan: Plan) {
    let (time, now) = signal::<U<96>, DefaultClock>();
    let (sample, samples) = chan::<Sample, DefaultClock>();
    let (miss, misses) = chan::<PollMiss, DefaultClock>();
    let (ok, synced) = signal();
    let (st, stratum) = signal();
    let (tr, trim) = signal();
    let (rd, dispersion) = signal();
    let (en, pulse) = signal();
    let mut dut = ClientSync::<BoardFrance, true>::default();
    let mut sim = Running::new(dut.run(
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
            signal().0,
            signal().0,
            rd,
            tr,
            signal().0,
            en,
        ),
    ));
    let mut withdrawal = None;
    let mut resumed = None;
    let mut first_trim = None;
    let mut peak_trim = 0;
    let mut previous = false;
    let mut before = 0;
    let mut after = 0;
    let mut fresh = [0u8; 4];
    let mut at_resume = None;
    let mut at_resume_disp = None;
    let (label, silence, back, end_slot) = match plan {
        Plan::Loss {
            single_slots,
            silent_slots,
        } => {
            let back_slot = single_slots + silent_slots;
            (
                format!("loss,{single_slots},{silent_slots},,,"),
                (silent_slots > 0).then_some(single_slots * GAP),
                Some(back_slot * GAP),
                back_slot + 32,
            )
        }
        Plan::Offset {
            responding,
            shifted,
            sign,
        } => (
            format!("offset,0,0,{responding},{shifted},{sign}"),
            None,
            None,
            80,
        ),
    };
    // Eight complete polls before the change. Equal delays on successive
    // polls of each peer give precedence to its most recent sample.
    for slot in -32i64..=end_slot {
        let start = slot * GAP;
        let peer = slot.rem_euclid(4) as u8;
        if slot == 0 {
            before = stratum.get().raw();
            assert!(previous && before == 2);
        }
        // Include the grace expiry 100 ms after each potential loss of
        // selection. Count SYNC edges, using the local time at each edge.
        for window in [0, NS / 10] {
            if window != 0 && (slot < 0 || !previous) {
                continue;
            }
            for edge in -32..SETTLE {
                let t = start + window + edge * TICK;
                let local = ORIGIN + (t as i128 * SECOND).div_euclid(NS as i128);
                time.set(U::new(local as u128 & !0xffff));
                if window == 0 && edge == 0 {
                    if let Some(offset) = plan.event(slot, peer) {
                        let delay = (5 + peer as u64) * (Q32 as u64) / 1000;
                        assert!(sample.ready().to_bool());
                        sample.send(Sample {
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
                        if back.is_some_and(|b| t >= b) {
                            fresh[peer as usize] += 1;
                        }
                    } else {
                        assert!(miss.ready().to_bool());
                        miss.send(PollMiss {
                            epoch: U::from(0u16),
                            peer: U::from(peer),
                            demobilize: Bit::Zero,
                        });
                    }
                }
                sim.cycle();
                assert!(!pulse.get().to_bool(), "unexpected phase step at {t}");
                let lock = synced.get().to_bool();
                let level = stratum.get().raw();
                let rate = (trim.get().raw() as i32).unsigned_abs();
                assert!(rate as u128 <= MAXTRIM);
                if t >= 0 {
                    assert_eq!(level, if lock { 2 } else { 16 });
                    if rate > 0 {
                        if let Plan::Offset { sign, .. } = plan {
                            assert_eq!((trim.get().raw() as i32).signum() as i64, sign);
                        }
                        first_trim.get_or_insert(t);
                        peak_trim = peak_trim.max(rate);
                    }
                    if !lock && previous {
                        assert!(withdrawal.replace(t).is_none(), "second withdrawal at {t}");
                    }
                    if lock && !previous {
                        assert!(resumed.replace(t).is_none(), "second recovery at {t}");
                        at_resume_disp = Some(dispersion.get().raw() as i64);
                        at_resume = Some(
                            fresh
                                .iter()
                                .map(|n| n.to_string())
                                .collect::<Vec<_>>()
                                .join("/"),
                        );
                    }
                }
                previous = lock;
                after = level;
            }
        }
    }
    let lost_after = withdrawal.zip(silence).map(|(t, s)| t - s);
    let restored_after = resumed.zip(back).map(|(t, b)| t - b);
    writeln!(
        report,
        "{label},{before},{},{},{},{},{},{},{},{},{after},{},{peak_trim}",
        show(silence),
        show(withdrawal),
        show(lost_after),
        show(back),
        show(resumed),
        show(restored_after),
        at_resume.unwrap_or_default(),
        show(at_resume_disp),
        show(first_trim)
    )
    .unwrap();
    match plan {
        Plan::Loss { silent_slots, .. } => {
            assert!(previous && first_trim.is_none());
            if silent_slots > 0 {
                assert!(lost_after.is_some_and(|dt| dt > 0 && dt < silent_slots * GAP));
                assert!(restored_after.is_some_and(|dt| dt >= 0));
            } else {
                assert!(withdrawal.is_none());
            }
        }
        Plan::Offset {
            responding,
            shifted,
            ..
        } if shifted == responding => {
            assert!(withdrawal.is_some() && !previous && first_trim.is_some());
            assert_eq!(peak_trim as u128, MAXTRIM);
        }
        Plan::Offset { .. } => assert!(previous && withdrawal.is_none() && first_trim.is_none()),
    }
}

#[test]
fn staggered_sources() {
    assert_eq!(BoardFrance::POLL_LOG2, 6);
    let mut report = String::from(concat!(
        "case,single_loss_slots,total_loss_slots,responding_mask,shifted_mask,sign,",
        "stratum_before,silence_ns,withdrawal_ns,after_silence_ns,back_ns,",
        "republish_ns,after_back_ns,samples_at_republish,disp16_at_republish,stratum_end,first_nonzero_trim_ns,peak_abs_trim\n"
    ));
    for (single_slots, silent_slots) in [(32, 0), (0, 40), (32, 40)] {
        exercise(
            &mut report,
            Plan::Loss {
                single_slots,
                silent_slots,
            },
        );
    }
    for (responding, shifted) in [(15, 15), (7, 7), (15, 1)] {
        for sign in [1, -1] {
            exercise(
                &mut report,
                Plan::Offset {
                    responding,
                    shifted,
                    sign,
                },
            );
        }
    }
    std::fs::write("loop.csv", report).unwrap();
}
