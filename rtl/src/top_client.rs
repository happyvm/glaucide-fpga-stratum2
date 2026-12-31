// SPDX-License-Identifier: Apache-2.0
//! Common clock sources used by the native 32-bit NTP cores.
//! WarpClock accelerates the seconds-long protocol timers in simulation.
//! Its timestamps scale with the accelerated clock, so use the real clock
//! when measuring hardware timestamp accuracy.
use crate::clock::{DisciplinedClock, INCR};
use txhdl::comp::trace::Traceable;
use txhdl::comp::{join2, signal, Clock, DefaultClock, In, Out, Reg, Unit};
use txhdl::netlist::{Lower, Port};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

/// Public seed used by the standalone entropy tests. Board configurations
/// provide their own per-device seed via ConfigSet::ENTROPY_SEED.
pub const ENTROPY_SEED: u64 = 0x6E74_705F_7365_6564;

// ---------------------------------------------------------------------
// Clock sources
// ---------------------------------------------------------------------

/// A unit with the ports of [`DisciplinedClock`]: `trim`, `step`,
/// `step_en` in; `time`, `stepped` out.
pub trait ClockSource:
    Unit<(In<U<32>>, In<U<96>>, In<Bit>), (Out<U<96>>, Out<Bit>)> + Lower + Port + Traceable + Default
{
    /// Use the board's physical tick duration for TX accuracy checks.
    const REAL_TIME: bool = true;
}
impl<const PIPE: bool, const MASKED: bool> ClockSource
    for crate::clock::DisciplinedClockOf<PIPE, MASKED>
{
}

/// `(A - 1) * INCR`: what [`WarpAdd`] adds per cycle.
pub const fn warp_step(a: u64) -> u128 {
    (a as u128 - 1) * INCR
}

/// Simulation only: `time = time_in + warp`, `warp` growing by `(A - 1) *
/// INCR` per cycle (one 96-bit adder from a register output to the
/// output wire). See the the clock-acceleration note above.
#[derive(Trace, Default)]
pub struct WarpAdd<const A: u64> {
    pub warp: Reg<U<96>>,
}

#[lower]
impl<const A: u64> Unit<In<U<96>>, Out<U<96>>> for WarpAdd<A> {
    async fn run(&mut self, time_in: In<U<96>>, time: Out<U<96>>) {
        loop {
            DefaultClock::rising().await;
            let w = self.warp.get();
            time.set(time_in.get() + w);
            self.warp.set(w + U::<96>::new(warp_step(A)));
        }
    }
}

/// Simulation only: a [`DisciplinedClock`] running `A` times faster than
/// real time (the clock-acceleration note above). `clock` is the real clock (its `acc`
/// is where a test sets the start time), `add` the warp.
#[derive(Trace, Default)]
pub struct WarpClock<const A: u64> {
    pub clock: DisciplinedClock,
    pub add: WarpAdd<A>,
}

#[lower]
impl<const A: u64> Unit<(In<U<32>>, In<U<96>>, In<Bit>), (Out<U<96>>, Out<Bit>)> for WarpClock<A> {
    async fn run(
        &mut self,
        (trim, step, step_en): (In<U<32>>, In<U<96>>, In<Bit>),
        (time, stepped): (Out<U<96>>, Out<Bit>),
    ) {
        let (raw_o, raw) = signal::<U<96>, DefaultClock>();
        join2(
            self.clock.run((trim, step, step_en), (raw_o, stepped)),
            self.add.run(raw, time),
        )
        .await;
    }
}
impl<const A: u64> ClockSource for WarpClock<A> {
    const REAL_TIME: bool = A == 1;
}

pub use crate::clocked_helpers::LatAdj;
