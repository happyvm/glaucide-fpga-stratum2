// SPDX-License-Identifier: Apache-2.0
//! Tests of `SyncState` (T4.6). Expected values are literals produced by
//! the Python reference `tools/golden/ntpclient/sync.py` (see
//! `tools/golden/ntpclient/tests/test_sync.py`).
use crate::cosim::Running;
use ntp_fpga::ntp_types::Selected;
use ntp_fpga::sync_state::{SyncState, SyncStateOf, SELECTION_GRACE_Q32, SYNC_TIMEOUT_Q32};
use txhdl::comp::{chan, signal, tie, DefaultClock, In, Out, Tx, Unit};
use txhdl::types::{Bit, U};

const REFS: [u32; 4] = [0xC000_0263, 0xB70A_6091, 0x1111_1111, 0x2222_2222];
const PREC: u8 = 0xE8; // -24
/// 5000 s, 32.32.
const NOW: u64 = 5000 << 32;
/// Cycles for a change to cross the three pipeline stages and settle.
const SETTLE: usize = 8;

#[path = "support/ntp_rfc_sync_matrix.rs"]
mod rfc_sync_matrix;
#[path = "support/cosim.rs"]
mod cosim;

struct Bench {
    sim: Running<std::pin::Pin<Box<dyn std::future::Future<Output = ()>>>>,
    sel: Tx<Selected>,
    time: Out<U<96>>,
    servo: Out<Bit>,
    corrected_at: Out<U<64>>,
    prec: Out<U<8>>,
    synced: In<Bit>,
    stratum: In<U<8>>,
    ref_id: In<U<32>>,
    ref_ts: In<U<64>>,
    root_delay: In<U<32>>,
    root_disp: In<U<32>>,
    leap: In<U<2>>,
    boundary: In<U<32>>,
    clock_li: In<U<2>>,
}

#[derive(Debug, PartialEq, Clone, Copy)]
struct Snap {
    synced: bool,
    stratum: u8,
    ref_id: u32,
    ref_ts: u64,
    root_delay: u32,
    root_disp: u32,
    leap: u8,
}

fn bench() -> Bench {
    bench_for_epoch::<false>()
}

fn bench_for_epoch<const TAGGED: bool>() -> Bench {
    let (sel, sel_r) = chan::<Selected, DefaultClock>();
    let (time, time_i) = signal::<U<96>, DefaultClock>();
    let (servo, servo_i) = signal::<Bit, DefaultClock>();
    let (corrected_at, corrected_i) = signal::<U<64>, DefaultClock>();
    let (prec, prec_i) = signal::<U<8>, DefaultClock>();
    let (synced_o, synced) = signal::<Bit, DefaultClock>();
    let (stratum_o, stratum) = signal::<U<8>, DefaultClock>();
    let (ref_id_o, ref_id) = signal::<U<32>, DefaultClock>();
    let (ref_ts_o, ref_ts) = signal::<U<64>, DefaultClock>();
    let (rd_o, root_delay) = signal::<U<32>, DefaultClock>();
    let (rs_o, root_disp) = signal::<U<32>, DefaultClock>();
    let (leap_o, leap) = signal::<U<2>, DefaultClock>();
    let (clock_li_o, clock_li) = signal::<U<2>, DefaultClock>();
    let d: &'static mut SyncStateOf<TAGGED> = Box::leak(Box::default());
    let refs = REFS.map(|r| tie(U::<32>::from(r)));
    let (boundary_o, boundary) = signal::<U<32>, DefaultClock>();
    let [peer_ref0, peer_ref1, peer_ref2, peer_ref3] = refs;
    let fut: std::pin::Pin<Box<dyn std::future::Future<Output = ()>>> = Box::pin(crate::cosim::replay_run!(d,
        (sel_r, time_i, servo_i, corrected_i, prec_i, peer_ref0, peer_ref1, peer_ref2, peer_ref3),
        (synced_o, stratum_o, ref_id_o, ref_ts_o, rd_o, rs_o, leap_o, boundary_o, clock_li_o),
    ));
    let b = Bench {
        sim: Running::new(fut),
        sel,
        time,
        servo,
        corrected_at,
        prec,
        synced,
        stratum,
        ref_id,
        ref_ts,
        root_delay,
        root_disp,
        leap,
        boundary,
        clock_li,
    };
    b.time.set(U::<96>::new((NOW as u128) << 32));
    b.servo.set(Bit::from_bool(true));
    b.corrected_at.set(U::from(NOW));
    b.prec.set(U::<8>::from(PREC));
    b
}

impl Bench {
    fn set_time(&mut self, t: u64) {
        self.time.set(U::<96>::new((t as u128) << 32));
    }
    fn run(&mut self, n: usize) {
        for _ in 0..n {
            self.sim.cycle();
        }
    }
    fn push(&mut self, s: Selected) {
        while !self.sel.ready().to_bool() {
            self.sim.cycle();
        }
        self.sel.send(s);
        self.sim.cycle();
    }
    fn settle(&mut self) -> Snap {
        self.run(SETTLE);
        self.snap()
    }
    fn snap(&self) -> Snap {
        Snap {
            synced: self.synced.get().to_bool(),
            stratum: self.stratum.get().raw() as u8,
            ref_id: self.ref_id.get().raw() as u32,
            ref_ts: self.ref_ts.get().raw() as u64,
            root_delay: self.root_delay.get().raw() as u32,
            root_disp: self.root_disp.get().raw() as u32,
            leap: self.leap.get().raw() as u8,
        }
    }
}

/// The reference selection of the sync.py tests: stratum 1, peer 0,
/// root delay 0x333, root disp 0x666, delay 0x1234567, disp 0x100000,
/// jitter 0x200000, t4 = NOW.
fn sel() -> Selected {
    Selected {
        valid: Bit::from_bool(true),
        peer: U::<2>::from(0u8),
        stratum: U::<8>::from(1u8),
        root_delay: U::<32>::from(0x333u32),
        root_disp: U::<32>::from(0x666u32),
        delay: U::<64>::from(0x0123_4567u64),
        disp: U::<64>::from(0x10_0000u64),
        jitter: U::<64>::from(0x20_0000u64),
        t4: U::<64>::from(NOW),
        ..Default::default()
    }
}

fn unsynced(s: Snap) -> bool {
    !s.synced && s.stratum == 16 && s.leap == 3
}

#[test]
fn reset_is_unsynchronised() {
    let mut b = bench();
    let s = b.settle();
    assert!(unsynced(s));
    assert_eq!((s.ref_id, s.ref_ts, s.root_delay, s.root_disp), (0, 0, 0, 0));
}

#[test]
fn synchronises_on_a_valid_selected() {
    let mut b = bench();
    let mut x = sel();
    x.peer = U::<2>::from(1u8);
    b.push(x);
    let s = b.settle();
    assert_eq!(
        s,
        Snap {
            synced: true,
            stratum: 2,
            ref_id: REFS[1],
            ref_ts: NOW,
            root_delay: 0x333 + 0x124, // ceil16(0x1234567) = 0x124
            root_disp: 1966,           // 0x666 + ceil(0.005 * 65536)
            leap: 0,
        }
    );
}

#[test]
fn peer_index_selects_the_ref_id() {
    for p in 0..4u8 {
        let mut b = bench();
        let mut x = sel();
        x.peer = U::<2>::from(p);
        b.push(x);
        assert_eq!(b.settle().ref_id, REFS[p as usize]);
    }
}

#[test]
fn rfc5905_s7_3_current_sync_state_suppresses_leap_warnings() {
    let mut b = bench();
    assert!(unsynced(b.settle()));

    for (round, warning) in [1u8, 2, 0].into_iter().enumerate() {
        let now = NOW + ((round as u64 + 1) << 32);
        b.set_time(now);
        b.corrected_at.set(U::from(now));
        b.push(Selected {
            leap: U::from(warning),
            t4: U::from(now),
            ..sel()
        });
        let s = b.settle();
        assert_eq!(
            (s.synced, s.stratum, s.leap, s.ref_ts),
            (true, 2, 0, now),
            "upstream LI={warning}"
        );
    }

    b.servo.set(Bit::Zero);
    assert!(unsynced(b.settle()));
}

#[test]
fn rfc8633_s3_7_leap_warning_is_advertised_only_during_the_utc_last_day() {
    const DAY: u64 = 86_400;
    let observed = [
        (3_644_697_600u64, 1u8), // 2015-07-01 00:00 UTC, insertion
        (4_044_470_400u64, 2u8), // 2028-03-01 00:00 UTC, synthetic deletion
        (1_963_904u64, 1u8), // 2036-03-01, after the NTP era rollover
        (2_021_563_904u64, 2u8), // 2100-03-01, a non-leap century year
        (2_147_794_304u64, 1u8), // 2104-03-01
    ].map(|(month_start, warning)| {
        let mut b = bench();
        let times = [
            month_start - DAY - 1,
            month_start - DAY,
            month_start - 2,
            month_start + 2,
        ];
        let leap = times.map(|seconds| {
            let time = seconds << 32;
            b.set_time(time);
            b.corrected_at.set(U::from(time));
            b.push(Selected {
                leap: U::from(warning),
                t4: U::from(time),
                ..sel()
            });
            b.run(32);
            let state = b.settle();
            assert_eq!((state.synced, state.stratum), (true, 2));
            state.leap
        });
        (leap, [0, warning, warning, 0])
    });
    let (actual, expected): (Vec<_>, Vec<_>) = observed.into_iter().unzip();
    assert_eq!(actual, expected, "leap announcement at the UTC month boundary");
}

#[test]
fn calendar_finds_next_midnight_through_last_second_of_2136_unfolding() {
    let mut b = bench_for_epoch::<true>();
    // Wire seconds modulo 2^32, with UTC dates computed independently.
    for (seconds, midnight) in [
        (0xbc16_707fu32, 0xbc17_6700u32), // 2136-02-06 06:28:15
        (0xbc16_7080, 0xbc17_6700),       // 06:28:16, former overflow
        (0xbc17_66ff, 0xbc17_6700),       // 23:59:59
        (0xbc17_6700, 0xbc18_b880),       // 2136-02-07 00:00:00
        (0xbc17_c1ff, 0xbc18_b880),       // 06:28:15, last unfolded second
    ] {
        b.set_time(u64::from(seconds) << 32);
        b.run(24);
        assert_eq!(b.boundary.get().raw() as u32, midnight, "seconds={seconds:#x}");
    }
}

#[test]
fn rfc5905_s7_3_leap_clock_command_is_one_second_and_fires_once() {
    use ntp_fpga::client_sync::LeapApply;
    const BOUNDARY: u32 = 3_644_697_600;
    for warning in [1u8, 2u8] {
        let (time, time_i) = signal::<U<96>, DefaultClock>();
        let (li, li_i) = signal::<U<2>, DefaultClock>();
        let (status_o, status) = signal::<U<8>, DefaultClock>();
        let (step_o, step) = signal::<U<96>, DefaultClock>();
        let (pulse_o, pulse) = signal::<Bit, DefaultClock>();
        let mut dut = LeapApply::<true>::default();
        let mut sim = Running::new(crate::cosim::replay_run!(dut,
            (time_i, tie(U::from(2u8)), li_i, tie(U::from(warning)), tie(U::from(BOUNDARY)),
                tie(U::<96>::from(0u8)), tie(Bit::Zero)),
            (status_o, step_o, pulse_o, chan::<U<16>, DefaultClock>().0),
        ));
        let target = BOUNDARY - u32::from(warning == 2);
        time.set(U::new(((target - 1) as u128) << 64));
        li.set(U::from(warning));
        for _ in 0..4 { sim.cycle(); }
        assert_eq!(status.get().raw(), (2 | (warning << 6)) as u128);
        time.set(U::new((target as u128) << 64));
        let mut observed = vec![];
        for _ in 0..8 {
            sim.cycle();
            if pulse.get().to_bool() {
                observed.push(step.get().raw());
            }
        }
        let expected = if warning == 1 { (1u128 << 96) - (1u128 << 64) } else { 1u128 << 64 };
        assert_eq!(observed, [expected]);
        // In the insertion case the clock repeats the previous second.
        time.set(U::new(((target - 1) as u128) << 64));
        for _ in 0..4 { sim.cycle(); assert!(!pulse.get().to_bool()); }
        time.set(U::new((target as u128) << 64));
        for _ in 0..4 { sim.cycle(); assert!(!pulse.get().to_bool()); }
        assert_eq!(status.get().raw(), 2);
    }
}

#[test]
fn leap_deadline_requires_a_live_armed_vote_on_the_first_snapshot() {
    use ntp_fpga::client_sync::LeapApply;
    const BOUNDARY: u32 = 3_644_697_600;
    for vote in [1u8, 2u8] {
        let target = BOUNDARY - u32::from(vote == 2);
        for (prior, current, servo) in [(vote, 0, false), (0, vote, false), (vote, vote, true)] {
            let (time, input) = signal::<U<96>, DefaultClock>();
            let (warning, command) = signal::<U<2>, DefaultClock>();
            let (override_step, priority) = signal::<Bit, DefaultClock>();
            let (status_o, status) = signal::<U<8>, DefaultClock>();
            let (pulse_o, pulse) = signal::<Bit, DefaultClock>();
            let (notice, received) = chan::<U<16>, DefaultClock>();
            let mut dut = LeapApply::<true>::default();
            let mut sim = Running::new(crate::cosim::replay_run!(dut,
                (input, tie(U::from(2u8)), tie(U::from(vote)), command,
                    tie(U::from(BOUNDARY)), tie(U::<96>::from(1u8)), priority),
                (status_o, signal::<U<96>, DefaultClock>().0, pulse_o, notice),
            ));
            time.set(U::new(((target - 1) as u128) << 64));
            warning.set(U::from(prior));
            override_step.set(Bit::Zero);
            for _ in 0..4 { sim.cycle(); }
            for i in 0..8 {
                time.set(U::new(((target as u128) << 64) | (i << 61)));
                warning.set(U::from(if i == 0 { current } else { vote }));
                override_step.set(Bit::from_bool(i == 0 && servo));
                sim.cycle();
                assert_eq!(pulse.get().to_bool(), i == 0 && servo);
                assert_eq!(status.get().raw(), 2);
                assert!(received.recv().is_none());
            }
        }
    }
}

#[test]
fn last_moment_withdrawal_cancels_the_step_before_publication() {
    use ntp_fpga::client_sync::LeapApply;
    const BOUNDARY: u32 = 3_644_697_600;
    for warning in [1u8, 2u8] {
        let (time, time_i) = signal::<U<96>, DefaultClock>();
        let (command, command_i) = signal::<U<2>, DefaultClock>();
        let (status_o, status) = signal::<U<8>, DefaultClock>();
        let (pulse_o, pulse) = signal::<Bit, DefaultClock>();
        let mut dut = LeapApply::<true>::default();
        let mut sim = Running::new(crate::cosim::replay_run!(dut,
            (time_i, tie(U::from(2u8)), tie(U::from(warning)), command_i,
                tie(U::from(BOUNDARY)), tie(U::<96>::from(0u8)), tie(Bit::Zero)),
            (status_o, signal::<U<96>, DefaultClock>().0, pulse_o, chan::<U<16>, DefaultClock>().0),
        ));
        let target = BOUNDARY - u32::from(warning == 2);
        time.set(U::new(((target - 1) as u128) << 64));
        command.set(U::from(warning));
        for _ in 0..4 {
            sim.cycle();
        }
        // The last tick before the target still advertises the old snapshot.
        command.set(U::from(0u8));
        sim.cycle();
        assert_eq!(status.get().raw(), u128::from(2 | (warning << 6)));
        assert!(!pulse.get().to_bool());
        time.set(U::new((target as u128) << 64));
        for _ in 0..4 {
            sim.cycle();
            assert!(!pulse.get().to_bool());
        }
    }
}

#[test]
fn leap_step_changes_the_real_accumulator_by_exactly_one_second() {
    use ntp_fpga::client_sync::LeapApply;
    use ntp_fpga::clock::{DisciplinedClock, ACC_MOD, INCR};
    use ntp_fpga::split_clock::{ClockCommand, CommandReceive, FastCommandSend};
    use txhdl::comp::{chan, join2};
    const BOUNDARY: u32 = 3_644_697_600;
    for warning in [1u8, 2u8] {
        let (time_o, time) = signal::<U<96>, DefaultClock>();
        let time_feedback = time.clone();
        let (bootstrap, bootstrap_i) = signal::<U<96>, DefaultClock>();
        let (bootstrap_en, bootstrap_en_i) = signal::<Bit, DefaultClock>();
        let (status_o, _) = signal::<U<8>, DefaultClock>();
        let (step_o, step) = signal::<U<96>, DefaultClock>();
        let (step_en_o, step_en) = signal::<Bit, DefaultClock>();
        let (command_tx, command_rx) = chan::<ClockCommand, DefaultClock>();
        let (trim_o, trim) = signal::<U<32>, DefaultClock>();
        let (clock_step_o, clock_step) = signal::<U<96>, DefaultClock>();
        let (clock_pulse_o, clock_pulse) = signal::<Bit, DefaultClock>();
        let (stepped_o, stepped) = signal::<Bit, DefaultClock>();
        let mut controller = LeapApply::<true>::default();
        let mut send = FastCommandSend::default();
        let mut receive = CommandReceive::default();
        let mut clock = DisciplinedClock::default();
        let mut sim = Running::new(join2(
            join2(
                crate::cosim::replay_run!(receive, command_rx, (trim_o, clock_step_o, clock_pulse_o)),
                crate::cosim::replay_run!(clock, (trim, clock_step, clock_pulse), (time_o, stepped_o)),
            ),
            join2(
                crate::cosim::replay_run!(controller,
                    (time_feedback, tie(U::from(2u8)), tie(U::from(warning)), tie(U::from(warning)), tie(U::from(BOUNDARY)),
                        bootstrap_i, bootstrap_en_i),
                    (status_o, step_o, step_en_o, chan::<U<16>, DefaultClock>().0),
                ),
                crate::cosim::replay_run!(send, (tie(U::from(0u32)), step, step_en), command_tx),
            ),
        ));
        let target = BOUNDARY - u32::from(warning == 2);
        let start = ((target as u128) << 64) - 24 * INCR;
        bootstrap.set(U::new(start));
        bootstrap_en.set(Bit::One);
        sim.cycle();
        bootstrap_en.set(Bit::Zero);
        let mut last = time.get().raw();
        let mut events = 0;
        for _ in 0..80 {
            sim.cycle();
            let current = time.get().raw();
            if stepped.get().to_bool() && last > (1u128 << 64) {
                let delta = if warning == 1 { ACC_MOD - (1u128 << 64) } else { 1u128 << 64 };
                assert_eq!(current, (last + INCR + delta) % ACC_MOD);
                events += 1;
            }
            last = current;
        }
        assert_eq!(events, 1);
    }
}

#[test]
fn invalid_and_out_of_range_strata_are_unsynchronised() {
    for (valid, stratum, sync, out_st) in [
        (false, 1u8, false, 16u8),
        (true, 0, false, 16),
        (true, 1, true, 2),
        (true, 14, true, 15),
        (true, 15, false, 16),
        (true, 16, false, 16),
        (true, 255, false, 16),
    ] {
        let mut b = bench();
        let mut x = sel();
        x.valid = Bit::from_bool(valid);
        x.stratum = U::<8>::from(stratum);
        b.push(x);
        let s = b.settle();
        assert_eq!(s.synced, sync, "valid {valid} stratum {stratum}");
        assert_eq!(s.stratum, out_st);
        assert_eq!(s.leap, if sync { 0 } else { 3 });
    }
}

#[test]
fn an_unusable_selected_clears_sync_and_keeps_the_held_values() {
    let mut b = bench();
    let mut x = sel();
    x.peer = U::<2>::from(1u8);
    b.push(x);
    let good = b.settle();
    assert!(good.synced);
    b.set_time(NOW + (10 << 32));
    let mut bad = sel();
    bad.valid = Bit::from_bool(false);
    bad.peer = U::<2>::from(2u8);
    bad.stratum = U::<8>::from(3u8);
    b.push(bad);
    let s = b.settle();
    assert!(unsynced(s));
    // ref_id, ref_ts and roots keep their last synchronised value.
    assert_eq!(
        (s.ref_id, s.ref_ts, s.root_delay, s.root_disp),
        (good.ref_id, good.ref_ts, good.root_delay, 1976) // minimum increment plus 10 s of ageing
    );
    // A new usable Selected brings it back, with its own update time.
    b.corrected_at.set(U::from(NOW + (10 << 32)));
    b.push(sel());
    let s = b.settle();
    assert!(s.synced);
    assert_eq!((s.ref_id, s.ref_ts), (REFS[0], NOW + (10 << 32)));
}

#[test]
fn transient_loss_of_selection_between_peer_updates_preserves_sync() {
    let mut b = bench_for_epoch::<true>();
    b.push(sel());
    let good = b.settle();
    assert!(good.synced);
    let start = NOW + (1 << 32);
    b.set_time(start);
    // Selection emits a zero-valued Selected when the intervals of two
    // pairs of sources temporarily have no strict majority.
    b.push(Selected::default());
    assert!(b.settle().synced);
    for delay_ms in [1, 5, 15, 50] {
        b.set_time(start + ((delay_ms as u64) << 32) / 1000);
        b.push(Selected::default());
        let held = b.settle();
        assert!(held.synced);
        assert_eq!((held.stratum, held.ref_id, held.ref_ts), (2, good.ref_id, good.ref_ts));
    }
    let recovered = start + (60u64 << 32) / 1000;
    b.set_time(recovered);
    b.corrected_at.set(U::from(recovered));
    b.push(Selected { peer: U::from(2u8), t4: U::from(recovered), ..sel() });
    let now = b.settle();
    assert!(now.synced);
    assert_eq!(now.ref_id, REFS[2]);
}

#[test]
fn selection_grace_expires_without_a_new_majority_and_cannot_be_renewed() {
    let mut b = bench();
    b.push(sel());
    assert!(b.settle().synced);
    let start = NOW + (1 << 32);
    b.set_time(start);
    b.push(Selected::default());
    assert!(b.settle().synced);
    b.set_time(start + SELECTION_GRACE_Q32 - 1);
    b.push(Selected::default());
    assert!(b.settle().synced);
    b.set_time(start + SELECTION_GRACE_Q32);
    assert!(unsynced(b.settle()));
    b.push(Selected::default());
    assert!(unsynced(b.settle()));
    b.push(sel());
    assert!(b.settle().synced);
}

#[test]
fn discipline_loss_or_epoch_change_bypasses_selection_grace() {
    let mut b = bench_for_epoch::<true>();
    b.push(sel());
    assert!(b.settle().synced);
    b.push(Selected::default());
    assert!(b.settle().synced);
    b.servo.set(Bit::Zero);
    assert!(unsynced(b.settle()));
    b.servo.set(Bit::One);
    assert!(unsynced(b.settle()));
    b.push(sel());
    assert!(b.settle().synced);
    b.push(Selected::default());
    assert!(b.settle().synced);
    b.time.set(U::new(((NOW as u128) << 32) | 1));
    assert!(unsynced(b.settle()));
    b.push(Selected { epoch: U::from(1u16), ..sel() });
    assert!(b.settle().synced);
    b.push(Selected { epoch: U::from(1u16), valid: Bit::One, stratum: U::from(16u8), ..sel() });
    assert!(unsynced(b.settle()));
}

#[test]
fn double_step_does_not_republish_the_stored_selection() {
    for initial in 0..4u128 {
        let mut b = bench_for_epoch::<true>();
        let tag = U::new(initial);
        b.time.set(U::new(((NOW as u128) << 32) | initial));
        b.push(Selected { epoch: tag, ..sel() });
        assert!(b.settle().synced);
        // No intermediate sample and no change in seconds or parity.
        b.time.set(U::new(((NOW as u128) << 32) | (initial + 2)));
        assert!(unsynced(b.settle()));
        assert!(unsynced(b.settle()));
        b.push(Selected { epoch: tag, ..sel() });
        assert!(unsynced(b.settle()));
        b.push(Selected { epoch: U::new(initial + 2), ..sel() });
        assert!(b.settle().synced);
    }
}

#[test]
fn four_steps_invalidate_selection_and_exhaustion_prevents_refresh() {
    for initial in [0u128, 1, 0x7ffb, 0x7ffc, 0x7fff] {
        let mut b = bench_for_epoch::<true>();
        let tag = U::new(initial);
        b.time.set(U::new(((NOW as u128) << 32) | initial));
        b.push(Selected { epoch: tag, ..sel() });
        assert!(b.settle().synced);
        let current = initial + 4;
        b.time.set(U::new(((NOW as u128) << 32) | current));
        assert!(unsynced(b.settle()));
        b.push(Selected { epoch: tag, ..sel() });
        assert!(unsynced(b.settle()));
        b.push(Selected { epoch: U::new(current), ..sel() });
        if current < 0x8000 {
            assert!(b.settle().synced);
        } else {
            assert!(unsynced(b.settle()));
        }
    }
}

#[test]
fn servo_not_synced_is_unsynchronised() {
    let mut b = bench();
    b.push(sel());
    assert!(b.settle().synced);
    b.servo.set(Bit::from_bool(false));
    let s = b.settle();
    assert!(unsynced(s));
    assert_eq!(s.ref_id, REFS[0]); // held
    b.servo.set(Bit::from_bool(true));
    assert!(b.settle().synced);
}

#[test]
fn timeout_without_update() {
    let mut b = bench();
    b.push(sel());
    assert!(b.settle().synced);
    // Exactly at the limit: still synchronised.
    b.set_time(NOW + SYNC_TIMEOUT_Q32);
    assert!(b.settle().synced);
    // One 2^-32 s past it: not.
    b.time.set(U::<96>::new(((NOW + SYNC_TIMEOUT_Q32 + 1) as u128) << 32));
    let s = b.settle();
    assert!(unsynced(s));
    assert_eq!(s.ref_ts, NOW);
    // A fresh Selected (t4 moved on) revives it.
    let mut x = sel();
    x.t4 = U::<64>::from(NOW + SYNC_TIMEOUT_Q32 + 1);
    b.corrected_at.set(x.t4);
    b.push(x);
    let s = b.settle();
    assert!(s.synced);
    // F10: the published reference timestamp is rounded down to the second.
    assert_eq!(s.ref_ts, NOW + SYNC_TIMEOUT_Q32);
}

#[test]
fn rfc5905_s7_3_reselection_cannot_postpone_expiry_across_an_era() {
    let mut b = bench_for_epoch::<true>();
    let start = 0xffff_fffe_8000_0000u64;
    let rounded = 0xffff_fffe_0000_0000u64;
    // Keep every refresh above the 5 ms minimum to observe each change.
    let mut x = Selected { t4: U::from(start), disp: U::from(0x210_0000u64), ..sel() };
    b.set_time(start);
    b.corrected_at.set(x.t4);
    b.push(x);
    let first = b.settle();
    assert!(first.synced);
    assert_eq!(first.ref_ts, rounded);

    // The filter can refresh dispersion on every poll without ever
    // producing a more recent T4 for the servo. The 1024 s timeout is local.
    let mut prev = first;
    for seconds in (16..=1024u64).step_by(16) {
        b.set_time(start.wrapping_add(seconds << 32));
        x.disp = U::from(0x210_0000u64 + (seconds << 16));
        b.push(x);
        let s = b.settle();
        assert!(s.synced, "age {seconds}");
        assert_eq!(s.ref_ts, rounded);
        assert!(s.root_disp >= prev.root_disp + 16);
        prev = s;
    }
    let now = start.wrapping_add((1024 << 32) + 1);
    b.set_time(now);
    b.push(x);
    let expired = b.settle();
    assert!(unsynced(expired));
    assert_eq!((expired.ref_ts, expired.root_disp), (rounded, prev.root_disp));

    x.t4 = U::from(now);
    b.corrected_at.set(x.t4);
    b.push(x);
    let recovered = b.settle();
    assert!(recovered.synced);
    assert_eq!(recovered.ref_ts, 1022 << 32);
}

#[test]
fn clock_step_blocks_delayed_selections_and_preserves_the_new_deadline() {
    let mut b = bench_for_epoch::<true>();
    let set_epoch_one = |b: &Bench, now: u64| b.time.set(U::new(((now as u128) << 32) | 1));
    b.push(sel());
    assert!(b.settle().synced);

    // Both selections would still be fresh by time alone.
    let now = NOW + (1 << 32);
    set_epoch_one(&b, now);
    assert!(unsynced(b.settle()));
    b.push(sel());
    assert!(unsynced(b.settle()));

    b.corrected_at.set(U::from(now));
    b.push(Selected {
        epoch: U::from(1u16),
        peer: U::from(2u8),
        stratum: U::from(14u8),
        t4: U::from(now),
        ..sel()
    });
    let fresh = b.settle();
    assert!(fresh.synced);
    assert_eq!((fresh.stratum, fresh.ref_id, fresh.ref_ts), (15, REFS[2], now));
    b.push(Selected { valid: Bit::Zero, ..sel() });
    assert_eq!(b.settle(), fresh);

    set_epoch_one(&b, now + SYNC_TIMEOUT_Q32);
    b.push(sel());
    let at_limit = b.settle();
    assert!(at_limit.synced);
    assert_eq!((at_limit.ref_id, at_limit.ref_ts), (REFS[2], now));
    set_epoch_one(&b, now + SYNC_TIMEOUT_Q32 + 1);
    assert!(unsynced(b.settle()));
}

// RFC 5905 §§7.2, 11.2.3 (Figure 25), 12. Independent wide arithmetic.
// The board uses the 5 ms parameter from Figure 6. The clock adds age
// after this local increment and rounds just once for the 16.16 header.
fn advertised_dispersion(x: Selected, age: u64, precision: u8) -> u32 {
    let theta = (x.offset.raw() as i64).unsigned_abs() as u128;
    let resolution = 1u128 << (32 + (precision as i8).clamp(-32, 0));
    let local = x.disp.raw() + x.jitter.raw().max(resolution) + theta;
    let minimum = (1u128 << 32).div_ceil(200);
    let drift = (15u128 << 32).div_ceil(1_000_000) * u128::from(age);
    let extra = ((local.max(minimum) << 32) + drift).div_ceil(1 << 48);
    (x.root_disp.raw() + extra).min(u32::MAX as u128) as u32
}

#[test]
fn rfc5905_s7_2_minimum_dispersion_is_an_increment_at_each_hop() {
    let mut b = bench_for_epoch::<true>();
    let mut base = 0u32;
    for level in 1..=14u8 {
        let x = Selected {
            stratum: U::from(level),
            root_disp: U::from(base),
            disp: U::from(0u64),
            jitter: U::from(0u64),
            ..sel()
        };
        b.push(x);
        let s = b.settle();
        assert_eq!((s.synced, s.stratum), (true, level + 1));
        // 5 ms × 65536 rounds up to 328. Never floor the entire path.
        assert_eq!(s.root_disp, base + 328, "stratum {level}");
        base = s.root_disp;
    }
}

#[test]
fn rfc5905_s11_2_3_local_dispersion_includes_absolute_combined_offset() {
    let mut b = bench();
    for theta in [
        0i64,
        1,
        -1,
        1 << 24,
        -(1 << 24),
        1 << 29,
        -(1 << 29),
        i64::MAX,
        i64::MIN,
    ] {
        let x = Selected {
            offset: U::from(theta as u64),
            disp: U::from(1u64 << 25),
            ..sel()
        };
        b.push(x);
        let s = b.settle();
        assert_eq!(
            s.root_disp,
            advertised_dispersion(x, 0, PREC),
            "offset={theta}"
        );
        assert_eq!((s.root_delay, s.ref_ts), (0x457, NOW));
    }
}

#[test]
fn rfc5905_s11_2_3_dispersion_sums_before_rounding_and_never_wraps() {
    let mut b = bench_for_epoch::<true>();
    for base in [0u32, 0x3333, u32::MAX - 512, u32::MAX] {
        for (disp, jitter, magnitude) in [
            (1u64 << 24, 1u64 << 23, 0u64),
            ((1 << 24) - 1, (1 << 23) - 1, 1),
            ((1 << 24) - 1, (1 << 23) - 1, 2),
            ((1 << 24) - 1, (1 << 23) - 1, 3),
            (u64::MAX, u64::MAX, 1 << 63),
        ] {
            for offset in [magnitude, magnitude.wrapping_neg()] {
                let x = Selected {
                    root_disp: U::from(base),
                    disp: U::from(disp),
                    jitter: U::from(jitter),
                    offset: U::from(offset),
                    ..sel()
                };
                b.push(x);
                assert_eq!(b.settle().root_disp, advertised_dispersion(x, 0, PREC));
            }
        }
    }
}

#[test]
fn rfc5905_s12_minimum_increment_ages_through_wrap_without_compounding() {
    let mut b = bench_for_epoch::<true>();
    let start = u64::MAX - (10 << 32);
    let x = Selected {
        t4: U::from(start),
        ..sel()
    };
    b.corrected_at.set(x.t4);
    b.set_time(start);
    b.push(x);
    for seconds in [0, 1, 10, 11, 64, 512, 1024] {
        let age = (seconds as u64) << 32;
        b.set_time(start.wrapping_add(age));
        let s = b.settle();
        assert!(s.synced);
        assert_eq!(
            s.root_disp,
            advertised_dispersion(x, age, PREC),
            "age={seconds}"
        );
        b.push(x);
        assert_eq!(b.settle(), s, "counted the same age twice");
    }
}

#[test]
fn rfc5905_s7_2_all_precision_exponents_respect_the_increment_floor() {
    let mut b = bench();
    for precision in 0..=u8::MAX {
        b.prec.set(U::from(precision));
        // A tiny local error exposes the minimum, while the near-boundary
        // case makes even one extra 32.32 tick visible in the wire field.
        for disp in [0u64, (1 << 26) - 1, 1 << 26] {
            let x = Selected {
                disp: U::from(disp),
                jitter: U::from(0u64),
                ..sel()
            };
            b.push(x);
            assert_eq!(
                b.settle().root_disp,
                advertised_dispersion(x, 0, precision),
                "precision={}, disp={disp}",
                precision as i8,
            );
        }
    }
}

#[test]
fn rfc5905_s11_2_3_back_to_back_updates_keep_each_peers_metrics_together() {
    let mut b = bench_for_epoch::<true>();
    let mut expected = std::collections::VecDeque::new();
    for i in 0..64u64 {
        let theta = [0i64, 1 << 25, -(1 << 26), i64::MIN][i as usize % 4];
        let x = Selected {
            peer: U::from((i % 4) as u8),
            offset: U::from(theta as u64),
            stratum: U::from((i % 14 + 1) as u8),
            root_disp: U::from((i * 13) as u32),
            root_delay: U::from((i * 5) as u32),
            delay: U::from((i + 1) << 16),
            t4: U::from(NOW - (i << 32)),
            ..sel()
        };
        expected.push_back(Snap {
            synced: true,
            stratum: (i % 14 + 2) as u8,
            ref_id: REFS[i as usize % 4],
            ref_ts: NOW,
            root_delay: (6 * i + 1) as u32,
            root_disp: advertised_dispersion(x, i << 32, PREC),
            leap: 0,
        });
        b.push(x);
        if b.snap().synced {
            assert_eq!(b.snap(), expected.pop_front().unwrap(), "input {i}");
        }
    }
    for snapshot in expected {
        b.run(1);
        assert_eq!(b.snap(), snapshot);
    }
}

#[test]
fn root_metrics_round_up_once_and_saturate_without_wrapping() {
    let mut b = bench();
    // At T4 there is no ageing. Sum the Q32 terms at full width before
    // converting to the 16.16 fields published on the wire.
    let q16 = |base: u32, extra: u128| {
        (u128::from(base) + extra.div_ceil(1 << 16)).min(u128::from(u32::MAX)) as u32
    };
    for base in [0u32, 0x1234, u32::MAX - 1] {
        for delay in [0u64, 1, 65535, 65536, 65537, u64::MAX] {
            for (disp, jitter) in [
                (65279u64, 0u64),
                (65280, 255),
                (65280, 256),
                (65280, 257),
                (0x0200_feff, 0),
                (0x0200_ff00, 256),
                (0x0200_ff00, 257),
                (65535, 65537),
                (u64::MAX, u64::MAX),
            ] {
                b.push(Selected {
                    root_delay: U::from(base),
                    root_disp: U::from(base),
                    delay: U::from(delay),
                    disp: U::from(disp),
                    jitter: U::from(jitter),
                    ..sel()
                });
                let s = b.settle();
                assert!(s.synced);
                assert_eq!(
                    (s.root_delay, s.root_disp),
                    (
                        (i128::from(base as i32) + i128::from(delay.div_ceil(1 << 16)))
                            .min(i128::from(i32::MAX)) as i32 as u32,
                        q16(
                            base,
                            (u128::from(disp) + u128::from(jitter.max(256))).max(21_474_837)
                        )
                    ),
                    "base={base}, delay={delay}, disp={disp}, jitter={jitter}"
                );
            }
        }
    }
}

#[test]
fn ref_ts_is_rounded_down_to_a_whole_second() {
    // F10: the fraction of the update time is never published, whatever it is.
    for frac in [0u64, 1, 0x7FFF_FFFF, 0x8000_0000, 0xFFFF_FFFF, 0x1234_5678] {
        let mut b = bench();
        let t = NOW + 77 * (1u64 << 32) + frac;
        b.set_time(t);
        b.corrected_at.set(U::from(t));
        b.run(4);
        let mut x = sel();
        x.t4 = U::<64>::from(t);
        b.push(x);
        let s = b.settle();
        assert!(s.synced, "frac {frac:#x}");
        assert_eq!(s.ref_ts & 0xFFFF_FFFF, 0, "fraction leaked, frac {frac:#x}");
        assert_eq!(s.ref_ts, t & !0xFFFF_FFFF, "frac {frac:#x}");
    }
}

#[test]
fn a_stalled_input_keeps_the_state_until_the_timeout() {
    let mut b = bench();
    b.push(sel());
    let first = b.settle();
    // 300 cycles with nothing on the channel: nothing changes.
    b.run(300);
    assert_eq!(b.snap(), first);
}

// RFC 5905 §12. PHI is applied continuously by the FPGA. Check each
// second against one 128-bit calculation from the original sample:
// rounding the advertised 16.16 dispersion at every update would drift.
#[test]
fn rfc5905_s12_dispersion_ages_once_per_second_across_the_era() {
    let mut b = bench_for_epoch::<true>();
    let start = 0xffff_ff80_fedc_ba98u64;
    let mut x = sel();
    // An exact multiple of 2^-16 s above the minimum, including jitter.
    x.disp = U::from(0x210_0000u64);
    x.t4 = U::from(start);
    b.set_time(start);
    b.corrected_at.set(x.t4);
    b.push(x);
    let first = b.settle();
    let phi = ((15u128 << 32) + 500_000) / 1_000_000;
    for seconds in 0..=1024u64 {
        let age = seconds << 32;
        b.set_time(start.wrapping_add(age));
        let s = b.settle();
        let growth = (u128::from(age) * phi).div_ceil(1 << 48);
        assert_eq!(s.root_disp, 0x666 + 0x230 + growth as u32, "age={seconds}");
        assert!(s.synced);
        assert_eq!((s.root_delay, s.ref_ts), (first.root_delay, first.ref_ts));
    }
}

#[test]
fn rfc5905_s12_dispersion_rounds_up_only_after_adding_fractional_age() {
    // Choose dispersion and jitter so precisely one 32.32 tick remains
    // before the next 16.16 boundary. Probe the two adjacent ages.
    let mut b = bench_for_epoch::<true>();
    let x = Selected {
        disp: U::from((512u64 << 16) + 65_279),
        jitter: U::from(256u64),
        root_disp: U::from(0u32),
        ..sel()
    };
    b.push(x);
    let boundary = (1u64 << 32) / 64_425;
    for (age, expected) in [(0, 1), (1, 1), (boundary, 1), (boundary + 1, 2)] {
        b.set_time(NOW + age);
        let s = b.settle();
        assert!(s.synced);
        assert_eq!(s.root_disp, 512 + expected, "age={age}");
    }
}

#[test]
fn dispersion_grows_with_time() {
    let mut b = bench();
    b.push(sel());
    assert_eq!(b.settle().root_disp, 1966);
    b.set_time(NOW + (100 << 32));
    assert_eq!(b.settle().root_disp, 2064);
    b.set_time(NOW + (1000 << 32));
    let s = b.settle();
    assert!(s.synced);
    assert_eq!(s.root_disp, 2949);
    // The root delay does not grow.
    assert_eq!(s.root_delay, 0x457);
    // Same value from an older sample (t4 1000 s before, time unchanged).
    let mut b = bench();
    let mut x = sel();
    x.t4 = U::<64>::from(NOW - (1000 << 32));
    b.push(x);
    assert_eq!(b.settle().root_disp, 2949);
}

#[test]
fn dispersion_with_a_large_age() {
    // t4 = 0, time = 100000 s: age 100000 s (the Selected is fresh: it is
    // popped at that time).
    let mut b = bench();
    b.set_time(100_000u64 << 32);
    b.corrected_at.set(U::from(100_000u64 << 32));
    let mut x = sel();
    x.t4 = U::<64>::from(0u64);
    x.root_delay = U::<32>::from(0u32);
    x.root_disp = U::<32>::from(0u32);
    x.disp = U::<64>::from(0u64);
    x.jitter = U::<64>::from(0u64);
    b.push(x);
    let s = b.settle();
    assert!(s.synced);
    assert_eq!(s.root_disp, 98633);
}

#[test]
fn dispersion_saturates() {
    // Sum of the terms: 0xFFFFFFF0 + disp 2^40 (= 2^24 units of 16.16).
    let mut b = bench();
    let mut x = sel();
    x.root_disp = U::<32>::from(0xFFFF_FFF0u32);
    x.disp = U::<64>::from(1u64 << 40);
    b.push(x);
    assert_eq!(b.settle().root_disp, 0xFFFF_FFFF);
    // Use a large positive interval within half an era. A 4e9 s delta
    // instead represents a future T4 under the modular time convention.
    let mut b = bench();
    b.set_time(2_000_000_000u64 << 32);
    b.corrected_at.set(U::from(2_000_000_000u64 << 32));
    let mut x = sel();
    x.t4 = U::<64>::from(0u64);
    x.root_disp = U::<32>::from(0u32);
    x.disp = U::<64>::from(0u64);
    x.jitter = U::<64>::from(0u64);
    b.push(x);
    assert_eq!(b.settle().root_disp, 1_966_095_299);
    let mut b = bench();
    b.set_time(2_000_000_000u64 << 32);
    b.corrected_at.set(U::from(2_000_000_000u64 << 32));
    let mut x = sel();
    x.t4 = U::<64>::from(0u64);
    x.root_disp = U::<32>::from(3_000_000_000u32);
    x.disp = U::<64>::from(0u64);
    x.jitter = U::<64>::from(0u64);
    b.push(x);
    assert_eq!(b.settle().root_disp, 0xFFFF_FFFF);
    // Signed root delay saturates at the largest positive 16.16 value.
    let mut b = bench();
    let mut x = sel();
    x.root_delay = U::<32>::from(0x7FFF_FFFFu32);
    x.delay = U::<64>::from(1u64 << 32);
    b.push(x);
    assert_eq!(b.settle().root_delay, 0x7FFF_FFFF);
}

#[test]
fn jitter_floor_from_precision() {
    // Keep dispersion above MINDISP so even a one-tick jitter is visible.
    for (p, extra) in [(0xE8u8, 1u32), (0, 65536), (0xFF, 32768), (0xE0, 1), (0xDF, 1), (0x80, 1)] {
        let mut b = bench();
        b.prec.set(U::<8>::from(p));
        let mut x = sel();
        x.disp = U::<64>::from(512u64 << 16);
        x.jitter = U::<64>::from(0u64);
        x.root_disp = U::<32>::from(0u32);
        b.push(x);
        assert_eq!(b.settle().root_disp, 512 + extra, "precision {p:#x}");
    }
    // A jitter above the floor wins: 2^32 > 2^-24.
    let mut b = bench();
    let mut x = sel();
    x.disp = U::<64>::from(0u64);
    x.jitter = U::<64>::from(1u64 << 32);
    x.root_disp = U::<32>::from(0u32);
    b.push(x);
    assert_eq!(b.settle().root_disp, 65536);
}

#[test]
fn a_clock_stepped_back_counts_as_age_zero() {
    let mut b = bench();
    let mut x = sel();
    x.t4 = U::<64>::from(NOW + (50 << 32)); // t4 in the future of `time`
    b.push(x);
    let s = b.settle();
    assert!(s.synced);
    assert_eq!(s.root_disp, 1966);

    // One tick before zero is just before T4 at the start of the new era.
    let mut b = bench();
    b.set_time(u64::MAX);
    b.corrected_at.set(U::from(u64::MAX));
    let mut x = sel();
    x.t4 = U::from(0u64);
    b.push(x);
    assert_eq!(b.settle().root_disp, 1966);
    b.set_time(100 << 32);
    assert_eq!(b.settle().root_disp, 2064);
}

#[test]
fn the_pipeline_depth() {
    let mut b = bench();
    b.push(sel());
    let mut n = 0;
    while !b.snap().synced {
        b.run(1);
        n += 1;
        assert!(n < 20);
    }
    // 2 edges of input channel latency + 3 pipeline edges after the pop.
    assert_eq!(n, 5);
}

#[test]
fn lowers_to_verilog() {
    let v = crate::cosim::generated("sync_state", SyncState::verilog("sync_state"));
    assert!(v.contains("module sync_state"));
}

#[test]
fn upstream_generations_reject_first_late_selection_and_stale_withdrawal() {
    for epoch in [2u16, 4, 256, 0x4000, 0x7ffe] {
        let mut b = bench_for_epoch::<true>();
        b.time.set(U::new(((NOW as u128) << 32) | u128::from(epoch)));
        b.push(sel());
        assert!(unsynced(b.settle()));
        b.push(Selected { epoch: U::from(epoch), ..sel() });
        let good = b.settle();
        assert!(good.synced);
        // An invalid source in the old generation must not withdraw a valid one.
        b.push(Selected { stratum: U::from(16u8), ..sel() });
        let after = b.settle();
        assert!(after.synced);
        assert_eq!(after.stratum, good.stratum);
    }
}
