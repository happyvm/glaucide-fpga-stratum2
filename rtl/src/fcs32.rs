// SPDX-License-Identifier: Apache-2.0
//! Four-byte Ethernet CRC, FCS removal and padding/FCS generation.
use super::comp::{mux, Clock, DefaultClock, Reg, Rx, Tx, Unit};
use super::crc32::{INIT, RESIDUE};
use super::crc32_parallel::{crc1, crc2, crc3, crc4};
use super::stream::Ts;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{cover, lower, with, Trace};

#[lower]
pub fn crc_word(crc: U<32>, data: U<32>, keep: U<4>) -> U<32> {
    let c1 = crc1(crc, data);
    let c2 = crc2(crc, data);
    let c3 = crc3(crc, data);
    let c4 = crc4(crc, data);
    mux(
        keep.bit(0),
        c4,
        mux(keep.bit(1), c3, mux(keep.bit(2), c2, c1)),
    )
}
#[lower]
pub fn mask_word(data: U<32>, keep: U<4>) -> U<32> {
    (data & U::<32>::from(0xff000000u32))
        | mux(
            keep.bit(2),
            data & U::<32>::from(0x00ff0000u32),
            U::<32>::from(0u8),
        )
        | mux(
            keep.bit(1),
            data & U::<32>::from(0x0000ff00u32),
            U::<32>::from(0u8),
        )
        | mux(
            keep.bit(0),
            data & U::<32>::from(0x000000ffu32),
            U::<32>::from(0u8),
        )
}
#[lower]
pub fn wire_fcs(crc: U<32>) -> U<32> {
    let c = !crc;
    (c.slice::<0, 8>().zext::<32>() << 24u32)
        | (c.slice::<8, 8>().zext::<32>() << 16u32)
        | (c.slice::<16, 8>().zext::<32>() << 8u32)
        | c.slice::<24, 8>().zext::<32>()
}

#[derive(Trace, Default)]
pub struct FcsCheck32 {
    pub held: Reg<Bit>,
    pub data: Reg<U<32>>,
    pub crc: Reg<U<32>>,
    pub ts: Reg<Ts>,
    pub first_out: Reg<Bit>,
}
#[lower]
impl Unit<(Rx<FrameWord32>, Rx<Ts>), (Tx<FrameWord32>, Tx<Ts>)> for FcsCheck32 {
    async fn run(
        &mut self,
        (inp, stamps): (Rx<FrameWord32>, Rx<Ts>),
        (out, ots): (Tx<FrameWord32>, Tx<Ts>),
    ) {
        loop {
            DefaultClock::rising().await;
            let w = inp.head();
            let held = self.held.get();
            let first = self.first_out.get();
            let take = Bit::from(inp.peek().is_some())
                & (held | Bit::from(stamps.peek().is_some()))
                & (!held | (out.ready() & (!first | ots.ready())));
            let _ = inp.recv_if(take);
            let ts = stamps.recv_if(take & !held).unwrap_or_default();
            let next = crc_word(
                mux(held, self.crc.get(), U::<32>::from(INIT)),
                w.data,
                w.keep,
            );
            if (take & held & first).to_bool() {
                ots.send(self.ts.get());
            }
            if (take & held).to_bool() {
                out.send(FrameWord32 {
                    data: self.data.get(),
                    keep: mux(w.last, w.keep, U::<4>::from(15u8)),
                    last: w.last,
                    err: w.last & (w.err | Bit::from(next != RESIDUE)),
                });
            }
            with!(self <= {
                take ? {held: !w.last,data:w.data,crc:next,first_out: !held},
                take& !held ? ts:ts,
            });
        }
    }
}

#[derive(Trace, Default)]
pub struct FcsAppend32 {
    pub st: Reg<U<3>>,
    pub count: Reg<U<16>>,
    pub crc: Reg<U<32>>,
    pub data: Reg<U<32>>,
    pub n: Reg<U<3>>,
    pub error: Reg<Bit>,
}
#[lower]
impl Unit<Rx<FrameWord32>, Tx<FrameWord32>> for FcsAppend32 {
    async fn run(&mut self, inp: Rx<FrameWord32>, out: Tx<FrameWord32>) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let count = self.count.get();
            let w = inp.head();
            let take = Bit::from(st == 0u8) & Bit::from(inp.peek().is_some()) & out.ready();
            let _ = inp.recv_if(take);
            let n = word_bytes(w.keep);
            let total = count + n.zext::<16>();
            let pad = w.last & Bit::from(total < 60u8);
            let masked = mask_word(w.data, w.keep);
            let base = mux(Bit::from(count == 0u8), U::<32>::from(INIT), self.crc.get());
            let next = crc_word(
                base,
                mux(pad, masked, w.data),
                mux(pad, U::<4>::from(15u8), w.keep),
            );
            let padding = Bit::from(st == 1u8) & out.ready();
            let tail0 = Bit::from(st == 2u8) & out.ready();
            let fcs = Bit::from(st == 3u8) & out.ready();
            let tail1 = Bit::from(st == 4u8) & out.ready();
            let abort = take & w.last & w.err;
            let pass = take & (!w.last | pad) & !abort;
            let f = wire_fcs(self.crc.get());
            let n1 = Bit::from(self.n.get() == 1u8);
            let n2 = Bit::from(self.n.get() == 2u8);
            let n3 = Bit::from(self.n.get() == 3u8);
            let mixed = self.data.get()
                | mux(
                    n1,
                    f >> 8u32,
                    mux(n2, f >> 16u32, mux(n3, f >> 24u32, U::<32>::from(0u8))),
                );
            let rest = mux(n1, f << 24u32, mux(n2, f << 16u32, mux(n3, f << 8u32, f)));
            let data = mux(
                pass,
                mux(pad, masked, w.data),
                mux(
                    padding,
                    U::<32>::from(0u8),
                    mux(tail0, mixed, mux(tail1, rest, f)),
                ),
            );
            let abort_data = mux(
                Bit::from(n == 1u8),
                w.data & 0x00ffffffu32,
                mux(
                    Bit::from(n == 2u8),
                    w.data & 0xff00ffffu32,
                    mux(
                        Bit::from(n == 3u8),
                        w.data & 0xffff00ffu32,
                        w.data & 0xffffff00u32,
                    ),
                ),
            );
            let send = pass | padding | tail0 | fcs | tail1 | abort;
            if send.to_bool() {
                out.send(FrameWord32 {
                    data: mux(abort, abort_data, data),
                    keep: mux(
                        abort,
                        w.keep,
                        mux(tail1, word_keep(self.n.get()), U::<4>::from(15u8)),
                    ),
                    last: fcs | tail1 | abort,
                    err: abort | ((fcs | tail1) & self.error.get()),
                });
            }
            let pad_next = crc_word(self.crc.get(), U::<32>::from(0u8), U::<4>::from(15u8));
            cover!(
                (fcs | tail1) & Bit::from(count >= 64u8),
                "a long frame is sent complete"
            );
            cover!(take & pad & !abort, "a short frame is padded");
            cover!(
                (fcs | tail1) & Bit::from(count == 60u8),
                "a frame ends with its FCS at the minimum size"
            );
            with!(self <= {
                take ? {crc:next,count:mux(pad,count+4u8,total)},
                take&w.last ? {error:w.err,data:masked,n:n,
                    st:mux(pad,mux(Bit::from(count+4u8<60u8),U::<3>::from(1u8),U::<3>::from(3u8)),U::<3>::from(2u8))},
                padding ? {crc:pad_next,count:count+4u8},
                padding&Bit::from(count+4u8==60u8) ? st:U::<3>::from(3u8),
                tail0 ? st:U::<3>::from(4u8),
                fcs|tail1 ? {st:U::<3>::from(0u8),count:U::<16>::from(0u8)},
                abort ? {st:U::<3>::from(0u8),count:U::<16>::from(0u8)},
            });
        }
    }
}
