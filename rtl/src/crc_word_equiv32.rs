// SPDX-License-Identifier: Apache-2.0
//! Bounded equivalence of the parallel matrix against the byte CRC reference.
use crate::crc32::crc32_step;
use crate::fcs32::crc_word;
use crate::stream32::word_keep;
use txhdl::comp::{Clock, DefaultClock, In, Reg, Unit};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace};
#[derive(Trace, Default)]
pub struct CrcWordEquiv32 {
    pub active: Reg<Bit>,
    pub left: Reg<U<3>>,
    pub data: Reg<U<32>>,
    pub serial: Reg<U<32>>,
    pub parallel: Reg<U<32>>,
}
#[lower]
impl Unit<(In<U<32>>, In<U<32>>, In<U<2>>), ()> for CrcWordEquiv32 {
    async fn run(&mut self, (initial, word, nminus1): (In<U<32>>, In<U<32>>, In<U<2>>), _: ()) {
        loop {
            DefaultClock::rising().await;
            let active = self.active.get();
            let left = self.left.get();
            let done = active & Bit::from(left == 0u8);
            let step = active & Bit::from(left != 0u8);
            check!(
                !done | Bit::from(self.serial.get() == self.parallel.get()),
                "parallel CRC equals1..4 serial reference byte steps for all CRC/data bits"
            );
            let n = nminus1.get().zext::<3>() + 1u8;
            with!(self <= {
                !active ? {active:Bit::One,left:n-1u8,data:word.get()<<8u32,
                    serial:crc32_step(initial.get(),word.get().slice::<24,8>()),parallel:crc_word(initial.get(),word.get(),word_keep(n))},
                step ? {left:left-1u8,data:self.data.get()<<8u32,serial:crc32_step(self.serial.get(),self.data.get().slice::<24,8>())},
                done ? active:Bit::Zero,
            });
        }
    }
}
