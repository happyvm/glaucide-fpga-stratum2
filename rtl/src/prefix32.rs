// SPDX-License-Identifier: Apache-2.0
//! Fixed-header extraction and native word realignment. No byte serializer.
use super::comp::{mux, Clock, DefaultClock, Reg, Rx, Tx, Unit};
use super::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace, Transaction as TransactionDerive, Value as ValueDerive};

/// Header is right aligned to ceil(L/4) words, including the final word's
/// payload lanes for an unaligned header. complete/payload distinguish a
/// truncated header, an empty body, and a real body (including one byte).
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct PrefixHead32 {
    pub data: U<384, 3>,
    pub sum: U<32>,
    pub complete: Bit,
    pub payload: Bit,
}

/// `SUM_BITS` must hold the sum of all 16-bit words in the prefix.
/// A non-final input word always has all four lanes valid.
#[derive(Trace, Default)]
pub struct PrefixStrip32<const L: usize, const SUM_BITS: usize = 32> {
    pub st: Reg<U<2>>,
    pub count: Reg<U<16>>,
    pub data: Reg<U<384, 3>>,
    pub sum: Reg<U<SUM_BITS>>,
    pub complete: Reg<Bit>,
    pub payload: Reg<Bit>,
    pub tail: Reg<U<16>>,
    pub tail_n: Reg<U<3>>,
    pub ended: Reg<Bit>,
    pub error: Reg<Bit>,
}
#[lower]
impl<const L: usize, const SUM_BITS: usize> Unit<Rx<FrameWord32>, (Tx<PrefixHead32>, Tx<FrameWord32>)>
    for PrefixStrip32<L, SUM_BITS>
{
    async fn run(
        &mut self,
        inp: Rx<FrameWord32>,
        (head, out): (Tx<PrefixHead32>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let w = inp.head();
            let n = word_bytes(w.keep);
            let have = Bit::from(inp.peek().is_some());
            let aligned = Bit::from(L % 4 == 0);
            let hdr = Bit::from(st == 0u8);
            let body = Bit::from(st == 2u8);
            let tail = Bit::from(st == 3u8);
            let take = have & (hdr | (body & out.ready()));
            let _ = inp.recv_if(take);
            let count = self.count.get();
            let total = count + n.zext::<16>();
            let end_hdr = w.last | Bit::from(count + 4u8 >= L as u16);
            let complete = Bit::from(total >= L as u16);
            let payload = complete & (!w.last | Bit::from(total > L as u16));
            let data = (self.data.get() << 32u32) | w.data.zext_wide::<384, 3>();
            let low = mux(
                !aligned & end_hdr,
                U::<16>::from(0u8),
                w.data.slice::<0, 16>(),
            );
            let sum =
                self.sum.get() + w.data.slice::<16, 16>().zext::<SUM_BITS>() + low.zext::<SUM_BITS>();
            let send_h = Bit::from(st == 1u8) & head.ready();
            if send_h.to_bool() {
                head.send(PrefixHead32 {
                    data: self.data.get(),
                    sum: self.sum.get().zext::<32>(),
                    complete: self.complete.get(),
                    payload: self.payload.get(),
                });
            }
            let small = Bit::from(n <= 2u8);
            let final_body = w.last & (aligned | small);
            let shifted = (self.tail.get().zext::<32>() << 16u32) | (w.data >> 16u32);
            let odata = mux(
                tail,
                self.tail.get().zext::<32>() << 16u32,
                mux(aligned, w.data, shifted),
            );
            let okeep = mux(
                tail,
                word_keep(self.tail_n.get()),
                mux(
                    aligned,
                    w.keep,
                    mux(final_body, word_keep(n + 2u8), U::<4>::from(15u8)),
                ),
            );
            let send_b = take & body;
            let send_t = tail & out.ready();
            let send = send_b | send_t;
            let last = tail | final_body;
            if send.to_bool() {
                out.send(FrameWord32 {
                    data: odata,
                    keep: okeep,
                    last,
                    err: last & mux(tail, self.error.get(), w.err),
                });
            }
            check!(
                !send | last | Bit::from(okeep == 15u8),
                "FrameWord32: partial only with last"
            );
            assume!(!have | word_keep_valid(w.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!have | w.last | Bit::from(w.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!have | !w.err | w.last, "FrameWord32: err only with last");
            check!(!send_h | !self.payload.get() | self.complete.get(), "a payload descriptor requires a complete prefix");
            check!(!send | word_keep_valid(okeep), "FrameWord32: keep is contiguous and nonempty");
            cover!(send_h & !self.complete.get(), "a truncated prefix terminates without payload");
            cover!(send_h & self.complete.get() & self.payload.get(), "a complete prefix precedes its payload");
            let reset = (send_h & !self.payload.get()) | (send_b & final_body) | send_t;
            with!(self <= {
                take&hdr ? {count:total,data:data,sum:sum},
                take&hdr&end_hdr ? {st:U::<2>::from(1u8),complete:complete,payload:payload,
                    tail:w.data.slice::<0,16>(),tail_n:n-2u8,ended:w.last,error:w.err},
                send_h ? st:mux(self.payload.get(),mux(!aligned&self.ended.get(),U::<2>::from(3u8),U::<2>::from(2u8)),U::<2>::from(0u8)),
                send_b& !aligned ? {tail:w.data.slice::<0,16>(),tail_n:n-2u8,error:w.err},
                send_b& !aligned&w.last& !small ? st:U::<2>::from(3u8),
                reset ? {st:U::<2>::from(0u8),count:U::<16>::from(0u8),data:U::<384,3>::from(0u8),sum:U::<SUM_BITS>::from(0u8)},
            });
        }
    }
}
