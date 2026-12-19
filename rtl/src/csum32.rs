// SPDX-License-Identifier: Apache-2.0
//! Native 32-bit Internet checksum, with independent descriptor and data ports.
//!
//! One folded 16-bit seed precedes each packet. It is consumed atomically with
//! its first beat, so seeds for later packets may queue independently. Two
//! parallel partial sums accept one full beat per cycle. Packet completion is
//! pipelined: capture the partial sums, combine them, fold/complement them.
//! Three elastic result stages preserve order under arbitrary output stalls.
//! Only last beats may be partial; an odd final byte is padded with zero.
//!
//! Architecture inspired by the separated ingress/checksum paths of Taxi and
//! the staged checksum in Netnod's nts_rx_buffer. This is an independent
//! TxHDL implementation, not a translation of either project's RTL.
use super::comp::{mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, CsumOut};
use super::stream32::{word_bytes, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, lower, with, Trace};

/// Sum the two network-order 16-bit words, zero-padding an incomplete last beat.
#[lower]
pub fn word_sum(data: U<32>, keep: U<4>) -> U<32> {
    let a = mux(keep.bit(3), data.slice::<24, 8>(), U::<8>::from(0u8));
    let b = mux(keep.bit(2), data.slice::<16, 8>(), U::<8>::from(0u8));
    let c = mux(keep.bit(1), data.slice::<8, 8>(), U::<8>::from(0u8));
    let d = mux(keep.bit(0), data.slice::<0, 8>(), U::<8>::from(0u8));
    a.concat::<8, 16>(b).zext::<32>() + c.concat::<8, 16>(d).zext::<32>()
}

/// Prove the compact IPv4 arithmetic independently of its packet controller.
#[derive(Trace, Default)]
pub struct FoldedSumEquiv {}
#[lower]
impl Unit<(In<U<16>>, In<U<16>>), ()> for FoldedSumEquiv {
    async fn run(&mut self, (acc, word): (In<U<16>>, In<U<16>>), _: ()) {
        loop {
            DefaultClock::rising().await;
            let a = acc.get();
            let w = word.get();
            // Independent halves cover all 2^32 possible RX accumulators,
            // including 0xffff_ffff, unreachable by adding two words.
            let raw = a.concat::<16, 32>(w);
            check!(
                super::csum::csum_ok(raw) == Bit::from(csum_fold(raw) == 0xffffu16),
                "carry-free RX verdict equals the double fold for every accumulator"
            );
            let plain = a.zext::<32>() + w.zext::<32>();
            check!(
                super::csum::csum16_add(a, w) == csum_fold(plain),
                "folded addition equals the plain carry fold"
            );
            check!(
                super::csum::csum16_ok_after_add(a, w) == super::csum::csum_ok(plain),
                "direct folded verdict equals the plain verdict"
            );
        }
    }
}

#[derive(Trace, Default)]
pub struct Csum32 {
    pub active: Reg<Bit>,
    pub a: Reg<U<25>>,
    pub b: Reg<U<25>>,
    pub n: Reg<U<11>>,
    pub v0: Reg<Bit>,
    pub end_a: Reg<U<25>>,
    pub end_b: Reg<U<25>>,
    pub v1: Reg<Bit>,
    pub total: Reg<U<26>>,
    pub v2: Reg<Bit>,
    pub result: Reg<CsumOut>,
}

#[lower]
impl Unit<(Rx<FrameWord32>, Rx<U<16>>), Tx<CsumOut>> for Csum32 {
    async fn run(&mut self, (words, seeds): (Rx<FrameWord32>, Rx<U<16>>), out: Tx<CsumOut>) {
        loop {
            DefaultClock::rising().await;
            let send = self.v2.get() & out.ready();
            let room2 = !self.v2.get() | send;
            let move1 = self.v1.get() & room2;
            let room1 = !self.v1.get() | move1;
            let move0 = self.v0.get() & room1;
            let room0 = !self.v0.get() | move0;
            if send.to_bool() {
                out.send(self.result.get());
            }

            let w = words.head();
            let n = self.n.get();
            let first = !self.active.get();
            let last = w.last;
            check!(
                first == Bit::from(n == 0u8),
                "checksum packet-active bit matches the byte-count witness"
            );
            let have = Bit::from(words.peek().is_some());
            let seed_have = Bit::from(seeds.peek().is_some());
            let take = have & (!first | seed_have) & (!w.last | room0);
            let _ = words.recv_if(take);
            let _ = seeds.recv_if(take & first);
            let count = word_bytes(w.keep).zext::<11>();
            assume!(
                !have
                    | Bit::from(w.keep == 8u8)
                    | Bit::from(w.keep == 12u8)
                    | Bit::from(w.keep == 14u8)
                    | Bit::from(w.keep == 15u8),
                "checksum keep is contiguous and nonempty"
            );
            assume!(
                !have | w.last | Bit::from(w.keep == 15u8),
                "only a final checksum beat may be partial"
            );
            assume!(
                !take | Bit::from(n + count <= 1518u16),
                "checksum packet is at most 1518 bytes"
            );

            let zero16 = U::<16>::from(0u8);
            let hi = mux(
                w.keep.bit(2),
                w.data.slice::<16, 16>(),
                w.data.slice::<24, 8>().concat::<8, 16>(U::<8>::from(0u8)),
            );
            let lo = mux(
                w.keep.bit(0),
                w.data.slice::<0, 16>(),
                mux(
                    w.keep.bit(1),
                    w.data.slice::<8, 8>().concat::<8, 16>(U::<8>::from(0u8)),
                    zero16,
                ),
            );
            let base_a = mux(first, seeds.head().zext::<25>(), self.a.get());
            let base_b = self.b.get();
            let next_a = base_a + hi.zext::<25>();
            let next_b = base_b + lo.zext::<25>();
            check!(
                !take | Bit::from(next_a.zext::<26>() == base_a.zext::<26>() + hi.zext::<26>()),
                "high checksum lane does not overflow"
            );
            check!(
                !take | Bit::from(next_b.zext::<26>() == base_b.zext::<26>() + lo.zext::<26>()),
                "low checksum lane does not overflow"
            );
            check!(
                !first | Bit::from(self.a.get() == 0u8) & Bit::from(base_b == 0u8),
                "checksum lanes reset between packets"
            );
            let finish = take & w.last;
            let total = self.end_a.get().zext::<26>() + self.end_b.get().zext::<26>();
            let folded = csum_fold(self.total.get().zext::<32>());
            let result = CsumOut {
                sum: !folded,
                ok: Bit::from(folded == 0xffffu16),
            };
            with!(self <= {
                send ? v2:Bit::Zero,
                move1 ? {v1:Bit::Zero,v2:Bit::One,result:result},
                move0 ? {v0:Bit::Zero,v1:Bit::One,total:total},
                take ? {a:next_a,b:next_b,n:n+count,active: !last},
                finish ? {a:U::<25>::from(0u8),b:U::<25>::from(0u8),n:U::<11>::from(0u8),
                    v0:Bit::One,end_a:next_a,end_b:next_b},
            });
        }
    }
}
