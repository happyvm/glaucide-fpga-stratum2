// SPDX-License-Identifier: Apache-2.0
//! Native Ethernet prepend, MTU bound, padding and FCS. No byte gearbox.
use super::comp::{chan, join2, mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::eth_tx::EthHdr;
use super::fcs32::FcsAppend32;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};
#[derive(Trace, Default)]
pub struct EthPrepend32 {
    pub st: Reg<U<2>>,
    pub count: Reg<U<2>>,
    pub header: Reg<U<128>>,
    pub carry: Reg<U<16>>,
    pub n: Reg<U<3>>,
    pub error: Reg<Bit>,
}
#[lower]
impl Unit<(Rx<EthHdr>, Rx<FrameWord32>, In<U<48>>), Tx<FrameWord32>> for EthPrepend32 {
    async fn run(
        &mut self,
        (hdr, pay, mac): (Rx<EthHdr>, Rx<FrameWord32>, In<U<48>>),
        out: Tx<FrameWord32>,
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let h = hdr.head();
            let w = pay.head();
            let take_h = Bit::from(st == 0u8) & Bit::from(hdr.peek().is_some());
            let _ = hdr.recv_if(take_h);
            let send_h = Bit::from(st == 1u8) & out.ready();
            let take = Bit::from(st == 2u8) & Bit::from(pay.peek().is_some()) & out.ready();
            let _ = pay.recv_if(take);
            let tail = Bit::from(st == 3u8) & out.ready();
            let n = word_bytes(w.keep);
            let small = Bit::from(n <= 2u8);
            cover!(take & w.last & w.err, "a frame is aborted by the payload");
            let data = mux(
                send_h,
                self.header.get().slice::<96, 32>(),
                mux(
                    tail,
                    self.carry.get().zext::<32>() << 16u32,
                    (self.carry.get().zext::<32>() << 16u32) | (w.data >> 16u32),
                ),
            );
            let last = tail | (take & w.last & small);
            let keep = mux(
                tail,
                word_keep(self.n.get()),
                mux(last, word_keep(n + 2u8), U::<4>::from(15u8)),
            );
            if (send_h | take | tail).to_bool() {
                out.send(FrameWord32 {
                    data,
                    keep,
                    last,
                    err: last & mux(tail, self.error.get(), w.err),
                });
            }
            with!(self <= {
                take_h ? {st:U::<2>::from(1u8),count:U::<2>::from(0u8),
                    header:(h.dst.zext::<128>()<<80u32)|(mac.get().zext::<128>()<<32u32),carry:h.ethertype},
                send_h ? {header:self.header.get()<<32u32,count:self.count.get()+1u8},
                send_h&Bit::from(self.count.get()==2u8) ? st:U::<2>::from(2u8),
                take ? {carry:w.data.slice::<0,16>(),n:n-2u8,error:w.err},
                take&w.last ? st:mux(small,U::<2>::from(0u8),U::<2>::from(3u8)),
                tail ? st:U::<2>::from(0u8),
            });
        }
    }
}
#[derive(Trace, Default)]
pub struct FrameBound32 {
    pub drain: Reg<Bit>,
    pub count: Reg<U<16>>,
}
#[lower]
impl Unit<Rx<FrameWord32>, Tx<FrameWord32>> for FrameBound32 {
    async fn run(&mut self, inp: Rx<FrameWord32>, out: Tx<FrameWord32>) {
        loop {
            DefaultClock::rising().await;
            let w = inp.head();
            let drain = self.drain.get();
            let count = self.count.get();
            let n = word_bytes(w.keep).zext::<16>();
            let over = Bit::from(count + n > 1514u16);
            let take = Bit::from(inp.peek().is_some()) & (drain | out.ready());
            let _ = inp.recv_if(take);
            cover!(take & !drain & over, "a frame is aborted for length");
            let remaining = (U::<16>::from(1514u16) - count).slice::<0, 3>();
            let prefix = mux(
                Bit::from(remaining == 0u8),
                U::<32>::from(0u8),
                mux(
                    Bit::from(remaining == 1u8),
                    w.data & 0xff000000u32,
                    mux(
                        Bit::from(remaining == 2u8),
                        w.data & 0xffff0000u32,
                        w.data & 0xffffff00u32,
                    ),
                ),
            );
            if (take & !drain).to_bool() {
                out.send(FrameWord32 {
                    data: mux(over, prefix, w.data),
                    keep: mux(over, word_keep(remaining + 1u8), w.keep),
                    last: w.last | over,
                    err: w.err | over,
                });
            }
            check!(
                Bit::from(count <= 1514u16),
                "native Ethernet is bounded to1514 bytes before FCS"
            );
            with!(self <= {
                take& !drain ? count:count+n,
                take&over ? {drain: !w.last,count:U::<16>::from(0u8)},
                take&w.last ? {drain:Bit::Zero,count:U::<16>::from(0u8)},
            });
        }
    }
}
#[derive(Trace, Default)]
pub struct EthTx32 {
    pub prefix: EthPrepend32,
    pub bound: FrameBound32,
    pub fcs: FcsAppend32,
}
#[lower]
impl Unit<(Rx<EthHdr>, Rx<FrameWord32>, In<U<48>>, In<Bit>, In<Bit>), (Tx<FrameWord32>, Out<U<16>>, Out<Bit>)> for EthTx32 {
    async fn run(
        &mut self,
        (hdr, pay, mac, compare_t3, real_time): (Rx<EthHdr>, Rx<FrameWord32>, In<U<48>>, In<Bit>, In<Bit>),
        (out, body_len, finished): (Tx<FrameWord32>, Out<U<16>>, Out<Bit>),
    ) {
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (bt, br) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.prefix.run((hdr, pay, mac), pt),
            join2(self.bound.run(pr, bt), self.fcs.run((br, compare_t3, real_time), (out, body_len, finished))),
        )
        .await;
    }
}
