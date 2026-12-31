// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::clock::{DisciplinedClock, DisciplinedClockOf, INCR};
use ntp_fpga::clocks::{ClkNet50 as N, ClkSync25 as S};
use ntp_fpga::split_clock::{
    ClockCommand, CommandReceiver, CommandSend, ControlCross, EventCross, StatusReceive, StatusSend, TimeFeed,
};
use std::cell::RefCell;
use std::rc::Rc;
use txhdl::comp::{
    chan, join2, signal, tie, Clock, DefaultClock as F, Out, Reg, Unit,
};
use txhdl::types::{Bit, U};
#[derive(Default)]
struct TickTime {
    v: Reg<U<96>>,
}
impl Unit<(), Out<U<96>>> for TickTime {
    async fn run(&mut self, _: (), out: Out<U<96>>) {
        loop {
            F::rising().await;
            out.set(self.v.get());
            self.v.set(self.v.get() + U::<96>::new(INCR));
        }
    }
}
struct OffsetNet;
impl Clock for OffsetNet {
    const NAME: &'static str = "offset_net";
    const PERIOD: u64 = 4;
    const PHASE: u64 = 1;
}

fn event_cross_keeps_order<W: Clock, R: Clock>() {
    const COUNT: usize = 180;
    let value = |i: usize| U::<128>::new((i as u128 + 1) * 0x1234_5678_9abc_def0_fedc_ba98_7654u128);
    let (send, input) = chan::<U<128>, W>();
    let (output, recv) = chan::<U<128>, R>();
    let mut cross = EventCross::<U<128>, W, R>::default();
    let received = Rc::new(RefCell::new(Vec::new()));
    let results = received.clone();
    let driver = async {
        for i in 0..COUNT {
            loop {
                W::rising().await;
                if send.ready().to_bool() {
                    send.send(value(i));
                    break;
                }
            }
        }
    };
    let sink = async {
        for cycle in 0..8000 {
            R::rising().await;
            // Fill the registered channel, then exercise short and long stalls.
            if cycle % 79 >= 17 && cycle % 7 != 3 {
                if let Some(word) = recv.recv() {
                    results.borrow_mut().push(word);
                }
            }
        }
    };
    let mut sim = Running::new(join2(crate::cosim::replay_run!(cross, input, output), join2(driver, sink)));
    for _ in 0..65000 {
        sim.step();
    }
    assert_eq!(*received.borrow(), (0..COUNT).map(value).collect::<Vec<_>>());
}

#[test]
fn event_cross_preserves_wide_words_under_backpressure() {
    event_cross_keeps_order::<N, S>();
    event_cross_keeps_order::<S, OffsetNet>();
    event_cross_keeps_order::<F, N>();
}
fn time_feed<D: Clock, const DIV: u8>(initial: u128) -> bool {
    const MASK: u128 = (1u128 << 96) - 1;
    let mut source = TickTime {
        v: Reg::new(U::new(initial)),
    };
    let mut feed = TimeFeed::<D, DIV>::default();
    let (a, b) = signal::<U<96>, F>();
    let (c, d) = signal::<U<96>, D>();
    let src = source.v;
    let mut sim = Running::new(join2(source.run((), a), crate::cosim::replay_run!(feed, b, c)));
    let (mut last, mut updates, mut gap) = (0u128, 0u32, None);
    let mut wrapped = false;
    for _ in 0..4000 {
        sim.step();
        let v = d.get().raw();
        if v != 0 && v != last {
            if updates > 16 {
                assert_eq!(
                    v.wrapping_sub(last) & MASK,
                    INCR * DIV as u128,
                    "one coherent fast-time snapshot every destination cycle"
                );
                let g = src.get().raw().wrapping_sub(v) & MASK;
                wrapped |= v < last;
                if let Some(old) = gap {
                    assert_eq!(g, old, "snapshot age cannot accumulate");
                }
                gap = Some(g);
            }
            updates += 1;
            last = v;
        }
    }
    assert!(updates > 400);
    assert!(gap.unwrap() < INCR * 40);
    wrapped
}
#[test]
fn fast_time_to_network_has_fixed_age() {
    assert!(!time_feed::<N, 2>(0));
}
#[test]
fn fast_time_to_offset_network_is_coherent() {
    assert!(!time_feed::<OffsetNet, 2>(0));
}
#[test]
fn fast_time_to_discipline_has_fixed_age() {
    assert!(!time_feed::<S, 4>(0));
}

#[test]
fn time_snapshots_keep_their_phase_through_the_ntp_era_boundary() {
    let initial = (1u128 << 96) - 257 * INCR + 1;
    assert!(time_feed::<OffsetNet, 2>(initial));
    assert!(time_feed::<S, 4>(initial));
}

#[test]
fn steps_cross_once_and_keep_all_96_bits() {
    exercise_step_crossing::<false>();
}

#[test]
fn masked_steps_cross_once_and_are_zero_between_pulses() {
    exercise_step_crossing::<true>();
}

fn exercise_step_crossing<const MASKED: bool>() {
    let mut sender = CommandSend::default();
    let mut cdc = ControlCross::<ClockCommand, S, F>::default();
    let mut receive = CommandReceiver::<MASKED>::default();
    let mut clock = DisciplinedClockOf::<MASKED, MASKED>::default();
    let mut baseline = DisciplinedClock::default();
    let a = clock.acc;
    let b = baseline.acc;
    let applied = receive.applied;
    let (tr_o, tr) = signal::<U<32>, S>();
    let (st_o, st) = signal::<U<96>, S>();
    let (en_o, en) = signal::<Bit, S>();
    let (at, ar) = chan::<ClockCommand, S>();
    let (bt, br) = chan::<ClockCommand, F>();
    let (tro, tri) = signal::<U<32>, F>();
    let (sto, sti) = signal::<U<96>, F>();
    let (eo, ei) = signal::<Bit, F>();
    let (timeo, _) = signal::<U<96>, F>();
    let (marko, _) = signal::<Bit, F>();
    let (bo, _) = signal::<U<96>, F>();
    let (bmo, _) = signal::<Bit, F>();
    let mut sim = Running::new(join2(
        join2(crate::cosim::replay_run!(sender, (tr, st, en), at), crate::cosim::replay_run!(cdc, ar, bt)),
        join2(
            crate::cosim::replay_run!(receive, br, (tro, sto, eo)),
            join2(
                crate::cosim::replay_run!(clock, (tri, sti.clone(), ei.clone()), (timeo, marko)),
                crate::cosim::replay_run!(baseline,
                    (
                        tie(U::<32>::from(0u8)),
                        tie(U::<96>::from(0u8)),
                        tie(Bit::Zero),
                    ),
                    (bo, bmo),
                ),
            ),
        ),
    ));
    let mut expected = 0u128;
    let mut events = 0;
    let mask = (1u128 << 96) - 1;
    for i in 0..1200u64 {
        let slow = i / 8;
        let fire = (8..120).contains(&slow) && slow % 3 != 0;
        let mag = ((slow as u128) << 65) | ((slow as u128) << 31) | slow as u128;
        let delta = if slow % 2 == 0 {
            mag
        } else {
            (0u128.wrapping_sub(mag)) & mask
        };
        tr_o.set(U::<32>::from(0u8));
        st_o.set(U::<96>::new(delta));
        en_o.set(Bit::from_bool(fire));
        if i % 8 == 0 && fire {
            events += 1;
            expected = expected.wrapping_add(delta) & mask;
        }
        sim.step();
        if MASKED && !ei.get().to_bool() {
            assert_eq!(sti.get().raw(), 0, "inactive step bus must stay zero");
        }
    }
    assert_eq!(applied.get().raw(), events);
    assert_eq!(a.get().raw().wrapping_sub(b.get().raw()) & mask, expected);
}
#[test]
fn clock_commands_preserve_trim_and_step_pairing() {
    const COMMANDS: u32 = 96;
    let trim_for = |id: u32| id.wrapping_mul(0x9e37_79b9);
    let step_for = |id: u32| (u128::from(id) << 72) | (u128::from(!id) << 32) | u128::from(id);
    let mut sender = CommandSend::default();
    let mut cdc = ControlCross::default();
    let mut receiver = CommandReceiver::<true>::default();
    let applied = receiver.applied;
    let (trim_o, trim_i) = signal::<U<32>, S>();
    let (step_o, step_i) = signal::<U<96>, S>();
    let (pulse_o, pulse_i) = signal::<Bit, S>();
    let (send, cross_in) = chan::<ClockCommand, S>();
    let (cross_out, recv) = chan::<ClockCommand, F>();
    let (trim_dst, trim) = signal::<U<32>, F>();
    let (step_dst, step) = signal::<U<96>, F>();
    let (pulse_dst, pulse) = signal::<Bit, F>();
    let drive = async {
        for id in 1..=COMMANDS {
            S::rising().await;
            trim_o.set(U::from(trim_for(id)));
            step_o.set(U::from(step_for(id)));
            pulse_o.set(Bit::from_bool(id % 4 != 0));
        }
        S::rising().await;
        pulse_o.set(Bit::Zero);
    };
    let mut sim = Running::new(join2(
        join2(drive, crate::cosim::replay_run!(sender, (trim_i, step_i, pulse_i), send)),
        join2(
            crate::cosim::replay_run!(cdc, cross_in, cross_out),
            crate::cosim::replay_run!(receiver, recv, (trim_dst, step_dst, pulse_dst)),
        ),
    ));
    let mut last_trim = 0;
    let mut seen = 0;
    for _ in 0..1200 {
        sim.step();
        let current_trim = trim.get().raw() as u32;
        if current_trim != last_trim {
            seen += 1;
            assert!(seen <= COMMANDS);
            assert_eq!(current_trim, trim_for(seen), "trim order");
            let fire = seen % 4 != 0;
            assert_eq!(pulse.get().to_bool(), fire, "pulse for command {seen}");
            assert_eq!(step.get().raw(), if fire { step_for(seen) } else { 0 });
            last_trim = current_trim;
        }
    }
    assert_eq!(seen, COMMANDS);
    assert_eq!(applied.get().raw(), u128::from(COMMANDS - COMMANDS / 4));
    assert!(!pulse.get().to_bool());
    assert_eq!(step.get().raw(), 0);
}

#[test]
fn utc_leap_crosses_25_to_100_mhz_and_updates_the_accumulator_once() {
    use ntp_fpga::sync25::client_sync::LeapApply;
    const BOUNDARY: u32 = 3_644_697_600;
    let mask = (1u128 << 96) - 1;
    for warning in [1u8, 2u8] {
        let target = ((BOUNDARY - u32::from(warning == 2)) as u128) << 64;
        let initial = target - 256 * INCR;
        let mut clock = DisciplinedClockOf::<true, true>::default();
        clock.acc = Reg::new(U::from(initial));
        clock.g_valid = Reg::new(Bit::One);
        clock.g_prev = Reg::new(U::from(initial - INCR));
        clock.g_inc = Reg::new(U::from(INCR));
        clock.g_any = Reg::new(Bit::One);

        let mut feed = TimeFeed::<S, 4>::default();
        let mut leap = LeapApply::<true>::default();
        let mut send = CommandSend::default();
        let mut cross = ControlCross::default();
        let mut receive = CommandReceiver::<true>::default();
        let (fast_o, fast) = signal::<U<96>, F>();
        let time_probe = fast.clone();
        let (stepped_o, stepped) = signal::<Bit, F>();
        let (slow_o, slow) = signal::<U<96>, S>();
        let (status_o, _) = signal::<U<8>, S>();
        let (step_o, step) = signal::<U<96>, S>();
        let (pulse_o, pulse) = signal::<Bit, S>();
        let (commands, command_input) = chan::<ClockCommand, S>();
        let (command_output, command_receive) = chan::<ClockCommand, F>();
        let (trim_o, trim) = signal::<U<32>, F>();
        let (fast_step_o, fast_step) = signal::<U<96>, F>();
        let (fast_pulse_o, fast_pulse) = signal::<Bit, F>();
        // Match the production order: the registered command receiver drives
        // the clock's direct input wires before the accumulator reads them.
        // The channel crossings themselves are registered and remain independent.
        let mut sim = Running::new(join2(
            crate::cosim::replay_run!(receive, command_receive, (trim_o, fast_step_o, fast_pulse_o)),
            join2(
                join2(crate::cosim::replay_run!(clock, (trim, fast_step, fast_pulse), (fast_o, stepped_o)),
                    crate::cosim::replay_run!(feed, fast, slow_o)),
                join2(
                    crate::cosim::replay_run!(leap, (slow, tie(U::from(2u8)), tie(U::from(warning)), tie(U::from(warning)), tie(U::from(BOUNDARY)),
                        tie(U::<96>::from(0u8)), tie(Bit::Zero)), (status_o, step_o, pulse_o, chan::<U<16>, S>().0)),
                    join2(crate::cosim::replay_run!(send, (tie(U::<32>::from(0u8)), step, pulse), commands),
                        crate::cosim::replay_run!(cross, command_input, command_output)),
                ),
            ),
        ));
        let mut last_time = initial;
        let mut events = 0;
        for _ in 0..1500 {
            sim.step();
            let current = time_probe.get().raw();
            if current == last_time { continue; }
            if stepped.get().to_bool() {
                let delta = if warning == 1 { (1u128 << 96) - (1u128 << 64) } else { 1u128 << 64 };
                assert_eq!(current, (last_time + INCR + delta) & mask);
                let error_ns = (last_time + INCR - target) * 1_000_000_000 >> 64;
                assert!(error_ns < 1_000, "leap command delayed {error_ns} ns");
                eprintln!("LI={warning}: accumulator leap applied {error_ns} ns after nominal boundary");
                events += 1;
            }
            last_time = current;
        }
        assert_eq!(events, 1);
    }
}

#[test]
fn generation_exhaustion_survives_two_wraps_and_clears_on_reset() {
    use ntp_fpga::split_clock::EpochTime;
    let mut counter = EpochTime::default();
    let (time, raw) = signal::<U<96>, F>();
    let (step, stepped) = signal::<Bit, F>();
    let (out, snapshot) = signal::<U<96>, F>();
    let mut sim = Running::new(crate::cosim::replay_run!(counter, (raw, stepped), out));
    // Exercise every tag from reset, including back-to-back steps and
    // pauses. Raw low bits must not leak into the generation field.
    let mut jumps = 0u128;
    for cycle in 0..160_000u128 {
        let fire = cycle % 7 != 0;
        let value = (cycle << 64) | 0x1234_5678_89ab_cdef;
        time.set(U::new(value));
        step.set(Bit::from_bool(fire));
        sim.cycle();
        jumps += u128::from(fire);
        let tag = (jumps & 0x7fff) | if jumps >= 32768 { 0x8000 } else { 0 };
        assert_eq!(snapshot.get().raw(), (value & !0xffff) | tag, "step {jumps}");
    }
    assert!(jumps > 2 * 65536);
    step.set(Bit::Zero);
    txhdl::comp::set_reset(true);
    sim.cycle();
    txhdl::comp::set_reset(false);
    sim.cycle();
    assert_eq!(snapshot.get().raw() & 0xffff, 0);
}

#[test]
fn status_snapshots_never_mix_epochs() {
    exercise_status_crossing(0);
}

#[test]
fn clock_step_masks_status_until_the_three_stage_snapshot_catches_up() {
    exercise_status_crossing(1);
}

#[test]
fn double_step_masks_status_even_when_network_parity_is_unchanged() {
    exercise_status_crossing(2);
}

#[test]
fn four_steps_mask_status_even_when_both_low_bits_match() {
    exercise_status_crossing(4);
}

#[test]
fn generation_exhaustion_masks_even_matching_status() {
    exercise_status_crossing(0x8000);
}

fn exercise_status_crossing(increment: u32) {
    let steps = increment != 0;
    let mut sender = StatusSend::default();
    let mut cdc = EventCross::default();
    let mut receiver = StatusReceive::default();
    let (slow_time, slow) = signal::<U<96>, S>();
    let (network_time, net) = signal::<U<96>, N>();
    let (so, si) = signal::<Bit, S>();
    let (sto, sti) = signal::<U<8>, S>();
    let (io, ii) = signal::<U<32>, S>();
    let (i6o, i6i) = signal::<U<32>, S>();
    let (to, ti) = signal::<U<64>, S>();
    let (dlo, dli) = signal::<U<32>, S>();
    let (dso, dsi) = signal::<U<32>, S>();
    let (ot, orr) = chan::<_, S>();
    let (nt, nr) = chan::<_, N>();
    let (syo, sy) = signal::<Bit, N>();
    let (ssto, sst) = signal::<U<8>, N>();
    let (rio, ri) = signal::<U<32>, N>();
    let (ri6o, ri6) = signal::<U<32>, N>();
    let (rtso, rts) = signal::<U<64>, N>();
    let (rdlo, rdl) = signal::<U<32>, N>();
    let (rdso, rds) = signal::<U<32>, N>();
    let mut sim = Running::new(join2(
        crate::cosim::replay_run!(sender, (si, sti, ii, i6i, ti, dli, dsi, slow), ot),
        join2(
            crate::cosim::replay_run!(cdc, orr, nt),
            crate::cosim::replay_run!(receiver, (nr, net), (syo, ssto, rio, ri6o, rtso, rdlo, rdso)),
        ),
    ));
    // Vary the phase of each step relative to the acknowledged crossing.
    // The network sees the step one 50 MHz edge before the discipline.
    let epoch = |cycle: u32| ((cycle / 29) * increment).min(0x8000);
    let mut phases = [false; 4];
    let mut was_stale = false;
    let mut recoveries = 0;
    let mut last = 0;
    for i in 0..S::PERIOD * 490 {
        let x = (i / S::PERIOD + 1) as u32;
        let net_epoch = epoch(((i + N::PERIOD) / S::PERIOD + 1) as u32);
        slow_time.set(U::new(epoch(x) as u128));
        network_time.set(U::new(net_epoch as u128));
        so.set(Bit::from_bool(steps || x & 1 != 0));
        sto.set(U::<8>::new((x & 255) as u128));
        io.set(U::<32>::from(x));
        i6o.set(U::<32>::from(!x));
        to.set(U::<64>::from(((x as u64) << 32) | x as u64));
        dlo.set(U::<32>::from(x ^ 0xdeadbeef));
        dso.set(U::<32>::from(x.wrapping_mul(1234567)));
        sim.step();
        let got = ri.get().raw() as u32;
        if got != 0 {
            assert!(got >= last);
            last = got;
            assert_eq!(ri6.get().raw() as u32, !got);
            // RefID identifies the exact source cycle, even if the crossing
            // skipped intermediate snapshots while its channel was full.
            let stale = net_epoch == 0x8000 || epoch(got.saturating_sub(3)) != net_epoch;
            // Bit 5 inhibits transmission even during a generation mismatch.
            assert_eq!(sst.get().raw() as u32, if stale { 16 | (got & 32) } else { got & 255 });
            assert_eq!(sy.get().to_bool(), !stale && (steps || got & 1 != 0));
            if got >= 29 && got % 29 < 4 {
                phases[(got % 29) as usize] = true;
            }
            if was_stale && !stale {
                recoveries += 1;
            }
            was_stale = stale;
            assert_eq!(rts.get().raw() as u64, ((got as u64) << 32) | got as u64);
            assert_eq!(rdl.get().raw() as u32, got ^ 0xdeadbeef);
            assert_eq!(rds.get().raw() as u32, got.wrapping_mul(1234567));
        }
    }
    assert!(last > 465);
    if steps {
        assert_eq!(phases, [true; 4], "samples at offsets 0, 1, 2 and 3");
        if increment == 0x8000 {
            assert!(was_stale);
            assert_eq!(recoveries, 0);
        } else {
            assert_eq!(recoveries, 16, "each step invalidates and recovers once");
        }
    }
}

#[test]
fn sync25_ages_dispersion_and_expires_across_era_without_a_step() {
    use ntp_fpga::ntp_types::Selected;
    use ntp_fpga::sync25::sync_state::{SyncStateOf, SYNC_TIMEOUT_Q32};
    let (sel, input) = chan::<Selected, S>();
    let (time, now_in) = signal::<U<96>, S>();
    let (ok_o, ok) = signal::<Bit, S>();
    let (str_o, stratum) = signal::<U<8>, S>();
    let (rid, _) = signal::<U<32>, S>();
    let (rts, _) = signal::<U<64>, S>();
    let (delay, _) = signal::<U<32>, S>();
    let (disp_o, disp) = signal::<U<32>, S>();
    let (li_o, li) = signal::<U<2>, S>();
    let mut state = SyncStateOf::<true>::default();
    let start = 0xffff_fffe_0000_0000u64;
    let mut sim = Running::new(crate::cosim::replay_run!(state,
        (
            input, now_in, tie(Bit::One), tie(U::from(start)), tie(U::from(0xe8u8)),
            tie(U::from(1u8)), tie(U::from(2u8)), tie(U::from(3u8)), tie(U::from(4u8)),
        ),
        (ok_o, str_o, rid, rts, delay, disp_o, li_o, signal::<U<32>, S>().0, signal::<U<2>, S>().0),
    ));
    let set_time = |t: u64| time.set(U::new((t as u128) << 32));
    set_time(start);
    while !sel.ready().to_bool() {
        sim.step();
    }
    sel.send(Selected {
        valid: Bit::One,
        stratum: U::from(1u8),
        t4: U::from(start),
        ..Default::default()
    });
    let mut settle = || {
        for _ in 0..96 {
            sim.step();
        }
    };
    settle();
    let initial = disp.get().raw();
    assert!(ok.get().to_bool());
    set_time(start.wrapping_add(SYNC_TIMEOUT_Q32));
    settle();
    assert!(ok.get().to_bool());
    assert_eq!(stratum.get().raw(), 2);
    assert!(disp.get().raw() > initial);
    set_time(start.wrapping_add(SYNC_TIMEOUT_Q32 + 1));
    settle();
    assert!(!ok.get().to_bool());
    assert_eq!((stratum.get().raw(), li.get().raw()), (16, 3));
}
