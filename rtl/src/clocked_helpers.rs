// SPDX-License-Identifier: Apache-2.0
//! Clock-local helpers shared without duplicating their implementations.
use super::comp::{Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use std::marker::PhantomData;
use txhdl::types::Transaction;
use txhdl::types::Value;
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};
/// A channel source that never sends: the `valid` of its output is
/// constant 0 (a register that stays 0; synthesis removes it). Feeds the
/// inputs that have no producer yet.
#[derive(Trace)]
pub struct Idle<T: Transaction + Value> {
    /// Always 0.
    pub off: Reg<Bit>,
    /// Never sent; gives the output data a driver.
    pub v: Reg<T>,
}

impl<T: Transaction + Value> Default for Idle<T> {
    fn default() -> Self {
        Idle {
            off: Reg::default(),
            v: Reg::default(),
        }
    }
}

#[lower]
impl<T: Transaction + Value> Unit<(), Tx<T>> for Idle<T> {
    async fn run(&mut self, _i: (), out: Tx<T>) {
        loop {
            DefaultClock::rising().await;
            if self.off.get().to_bool() {
                out.send(self.v.get());
            }
        }
    }
}

/// A channel sink that takes everything: `ready` constant 1. Ends the
/// outputs that have no consumer yet.
#[derive(Trace)]
pub struct Drain<T> {
    _t: PhantomData<T>,
}

impl<T> Default for Drain<T> {
    fn default() -> Self {
        Drain { _t: PhantomData }
    }
}

#[lower]
impl<T: Transaction + Value> Unit<Rx<T>, ()> for Drain<T> {
    async fn run(&mut self, inp: Rx<T>, _o: ()) {
        loop {
            DefaultClock::rising().await;
            let _ = inp.recv();
        }
    }
}

#[derive(Trace, Default)]
pub struct LatAdj {}

#[lower]
impl Unit<(In<U<64>>, In<U<64>>), Out<U<64>>> for LatAdj {
    async fn run(&mut self, (inp, extra): (In<U<64>>, In<U<64>>), out: Out<U<64>>) {
        loop {
            DefaultClock::rising().await;
            out.set(
                inp.get()
                    + U::<64>::new(
                        crate::ntp_reply_route32::ps_to_ntp(super::CLOCK_PERIOD_PS) as u128
                    )
                    + extra.get(),
            );
        }
    }
}
