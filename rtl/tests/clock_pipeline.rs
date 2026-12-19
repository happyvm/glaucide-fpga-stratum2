#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use crate::cosim::Running;
use ntp_fpga::clock::{PipelinedDisciplinedClock, ACC_MOD, INCR, MAXTRIM};
use txhdl::comp::{signal, DefaultClock, Unit};
use txhdl::types::{Bit, U};

use txhdl::comp::Clock;
crate::cosim::replay_combination!(add96_select, ntp_fpga::clock::add96_select, (a: U<96>, b: U<96>) -> U<96>);

#[test]
fn carry_select_matches_full96_bit_addition() {
    let mask = ACC_MOD - 1;
    let boundaries = [
        0,
        1,
        (1u128 << 32) - 1,
        1u128 << 32,
        (1u128 << 64) - 1,
        1u128 << 64,
        mask,
    ];
    for a in boundaries {
        for b in boundaries {
            assert_eq!(
                add96_select(U::from(a), U::from(b)).raw(),
                a.wrapping_add(b) & mask
            );
        }
    }
    let mut r = 0x3967b85ca142ef0du128;
    for _ in 0..50_000 {
        r ^= r << 13;
        r ^= r >> 17;
        r ^= r << 43;
        let a = r & mask;
        r ^= r << 13;
        r ^= r >> 17;
        r ^= r << 43;
        let b = r & mask;
        assert_eq!(
            add96_select(U::from(a), U::from(b)).raw(),
            a.wrapping_add(b) & mask
        );
    }
}

#[test]
fn prepared_trim_keeps_every_tick_and_applies_each_step_once() {
    let (trim, ti) = signal::<U<32>, DefaultClock>();
    let (step, si) = signal::<U<96>, DefaultClock>();
    let (enable, ei) = signal::<Bit, DefaultClock>();
    let (to, time) = signal::<U<96>, DefaultClock>();
    let (so, stepped) = signal::<Bit, DefaultClock>();
    let mut clock = PipelinedDisciplinedClock::default();
    let mut sim = Running::new(crate::cosim::replay_run!(clock, (ti, si, ei), (to, so)));
    let mask = ACC_MOD - 1;
    let (mut model, mut last_step, mut prepared, mut previous_trim) = (0u128, false, INCR, 0i32);
    let mut rng = 0x8173_62a5_4f90_cdebu64;
    for i in 0..20_000 {
        rng ^= rng << 13;
        rng ^= rng >> 7;
        rng ^= rng << 17;
        let raw_trim = match i % 17 {
            0 => i32::MIN,
            1 => i32::MAX,
            2 => 0,
            _ => rng as i32,
        };
        let do_step = i % 31 == 0 || i % 31 == 1;
        let delta = (((rng as u128) << 32) | i as u128) & mask;
        trim.set(U::from(raw_trim as u32));
        step.set(U::from(delta));
        enable.set(Bit::from_bool(do_step));
        sim.cycle();
        assert_eq!(time.get().raw(), model, "time at cycle {i}");
        assert_eq!(
            stepped.get().to_bool(),
            last_step,
            "step pulse at cycle {i}"
        );
        model = model
            .wrapping_add(prepared)
            .wrapping_add(if do_step { delta } else { 0 })
            & mask;
        last_step = do_step;
        prepared = (INCR as i128
            + (previous_trim as i128).clamp(-(MAXTRIM as i128), MAXTRIM as i128))
            as u128;
        previous_trim = raw_trim;
    }
}
