// SPDX-License-Identifier: Apache-2.0
//! Native four-byte frame beats. The first wire byte is data[31:24].
//! keep[3:0] corresponds to data's four bytes in the same order. Non-final
//! beats have keep=1111; a final beat has 1000,1100,1110 or1111. Frames never
//! share a beat. err is meaningful only on last. Width converters belong
//! at the PHY boundary and in compatibility paths for the byte-wide cores.
use crate::stream::FrameByte;
use txhdl::comp::{mux, Clock, Reg, Rx, Tx, Unit};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace, Transaction as TransactionDerive, Value as ValueDerive};

#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct FrameWord32 {
    pub data: U<32>,
    pub keep: U<4>,
    pub last: Bit,
    pub err: Bit,
}

#[lower]
pub fn word_bytes(keep: U<4>) -> U<3> {
    keep.bit(3).zext::<3>()
        + keep.bit(2).zext::<3>()
        + keep.bit(1).zext::<3>()
        + keep.bit(0).zext::<3>()
}
#[lower]
pub fn word_keep(n: U<3>) -> U<4> {
    mux(
        n == 1u8,
        U::<4>::from(8u8),
        mux(
            n == 2u8,
            U::<4>::from(12u8),
            mux(n == 3u8, U::<4>::from(14u8), U::<4>::from(15u8)),
        ),
    )
}

#[lower]
pub fn word_keep_valid(keep: U<4>) -> Bit {
    Bit::from(keep == 8u8)
        | Bit::from(keep == 12u8)
        | Bit::from(keep == 14u8)
        | Bit::from(keep == 15u8)
}

#[derive(Trace)]
pub struct Pack32<C: Clock> {
    pub data: Reg<U<32>, C>,
    pub n: Reg<U<3>, C>,
    pub valid: Reg<Bit, C>,
    pub keep: Reg<U<4>, C>,
    pub last: Reg<Bit, C>,
    pub err: Reg<Bit, C>,
}
impl<C: Clock> Default for Pack32<C> {
    fn default() -> Self {
        Self {
            data: Reg::default(),
            n: Reg::default(),
            valid: Reg::default(),
            keep: Reg::default(),
            last: Reg::default(),
            err: Reg::default(),
        }
    }
}
#[lower]
impl<C: Clock> Unit<Rx<FrameByte, C>, Tx<FrameWord32, C>> for Pack32<C> {
    async fn run(&mut self, inp: Rx<FrameByte, C>, out: Tx<FrameWord32, C>) {
        loop {
            C::rising().await;
            let send = self.valid.get() & out.ready();
            check!(
                !send | word_keep_valid(self.keep.get()),
                "FrameWord32: keep is contiguous and nonempty"
            );
            check!(
                !send | self.last.get() | Bit::from(self.keep.get() == 15u8),
                "FrameWord32: partial only with last"
            );
            check!(
                !send | !self.err.get() | self.last.get(),
                "FrameWord32: err only with last"
            );
            if send.to_bool() {
                out.send(FrameWord32 {
                    data: self.data.get(),
                    keep: self.keep.get(),
                    last: self.last.get(),
                    err: self.err.get(),
                });
            }
            let room = !self.valid.get() | send;
            let take = room & Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(take);
            let b = inp.head();
            let n = self.n.get();
            let byte = b.data.zext::<32>();
            let placed = mux(
                n == 0u8,
                byte << 24u32,
                mux(n == 1u8, byte << 16u32, mux(n == 2u8, byte << 8u32, byte)),
            );
            let next = mux(n == 0u8, U::<32>::from(0u8), self.data.get()) | placed;
            let finish = take & (b.last | Bit::from(n == 3u8));
            check!(
                !take | Bit::from(n < 4u8),
                "packer has room for its accepted byte"
            );
            with!(self <= {
                send ? valid:Bit::Zero,
                take ? {data:next,n:n+U::<3>::from(1u8)},
                finish ? {valid:Bit::One,keep:word_keep(n+U::<3>::from(1u8)),last:b.last,err:b.last&b.err,n:U::<3>::from(0u8)},
            });
        }
    }
}

#[derive(Trace)]
pub struct Unpack32<C: Clock> {
    pub data: Reg<U<32>, C>,
    pub n: Reg<U<3>, C>,
    pub last: Reg<Bit, C>,
    pub err: Reg<Bit, C>,
}
impl<C: Clock> Default for Unpack32<C> {
    fn default() -> Self {
        Self {
            data: Reg::default(),
            n: Reg::default(),
            last: Reg::default(),
            err: Reg::default(),
        }
    }
}
#[lower]
impl<C: Clock> Unit<Rx<FrameWord32, C>, Tx<FrameByte, C>> for Unpack32<C> {
    async fn run(&mut self, inp: Rx<FrameWord32, C>, out: Tx<FrameByte, C>) {
        loop {
            C::rising().await;
            let n = self.n.get();
            let send = Bit::from(n != 0u8) & out.ready();
            let final_byte = Bit::from(n == 1u8);
            if send.to_bool() {
                out.send(FrameByte {
                    data: self.data.get().slice::<24, 8>(),
                    last: self.last.get() & final_byte,
                    err: self.err.get() & final_byte,
                });
            }
            let take =
                (Bit::from(n == 0u8) | (send & final_byte)) & Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(take);
            let b = inp.head();
            check!(
                !take
                    | (Bit::from(b.keep == 8u8)
                        | Bit::from(b.keep == 12u8)
                        | Bit::from(b.keep == 14u8)
                        | Bit::from(b.keep == 15u8)),
                "word keep is contiguous and nonempty"
            );
            check!(
                !take | b.last | Bit::from(b.keep == 15u8),
                "partial word terminates a frame"
            );
            check!(!take | !b.err | b.last, "word err only accompanies last");
            with!(self <= {
                send ? {data:self.data.get()<<8u32,n:n-U::<3>::from(1u8)},
                take ? {data:b.data,n:word_bytes(b.keep),last:b.last,err:b.err},
            });
        }
    }
}
