// SPDX-License-Identifier: Apache-2.0
//! Four-byte Ethernet CRC, FCS removal and padding/FCS generation.
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::crc32::{INIT, RESIDUE};
use super::crc32_parallel::{crc1, crc2, crc3, crc4};
use super::stream::RxStamp;
use super::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};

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
    pub ts: Reg<RxStamp>,
    pub first_out: Reg<Bit>,
    pub m_raw_bytes: Reg<U<12>>,
    pub m_out_bytes: Reg<U<12>>,
    pub m_previous: Reg<U<32>>,
}
#[lower]
impl Unit<(Rx<FrameWord32>, Rx<RxStamp>), (Tx<FrameWord32>, Tx<RxStamp>)> for FcsCheck32 {
    async fn run(
        &mut self,
        (inp, stamps): (Rx<FrameWord32>, Rx<RxStamp>),
        (out, ots): (Tx<FrameWord32>, Tx<RxStamp>),
    ) {
        loop {
            DefaultClock::rising().await;
            let w = inp.head();
            let held = self.held.get();
            let first = self.first_out.get();
            let take = Bit::from(inp.peek().is_some())
                & (held | Bit::from(stamps.peek().is_some()))
                & (!held | (out.ready() & (!first | ots.ready())));
            let count = word_bytes(w.keep).zext::<12>();
            let raw_count = self.m_raw_bytes.get();
            let out_count = self.m_out_bytes.get();
            assume!(!take | word_keep_valid(w.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!take | w.last | Bit::from(w.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!take | !w.err | w.last, "FrameWord32: err only with last");
            assume!(!take | Bit::from(raw_count + count <= 1518u16), "a frame has at most 1518 bytes (stream contract 3)");
            check!(!held | Bit::from(self.data.get() == self.m_previous.get()), "FCS output is the previously accepted raw word");
            check!(!held | Bit::from(raw_count == out_count + 4u8), "FCS removes exactly one retained word from the raw frame");
            check!(!held | (first == Bit::from(out_count == 0u8)), "FCS timestamps are paired with the first output beat");
            cover!(take & held & w.last, "FCS emits a frame with its checksum removed");
            cover!(take & !held & w.last, "a raw runt consumes no output frame or stamp");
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
                take ? {m_previous:w.data,m_raw_bytes:raw_count+count},
                take&held ? m_out_bytes:out_count + mux(w.last,count,U::<12>::from(4u8)),
                take&w.last ? {m_raw_bytes:U::<12>::from(0u8),m_out_bytes:U::<12>::from(0u8)},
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
impl Unit<(Rx<FrameWord32>, In<Bit>, In<Bit>), (Tx<FrameWord32>, Out<U<16>>, Out<Bit>)> for FcsAppend32 {
    async fn run(&mut self, (inp, compare_t3, real_time): (Rx<FrameWord32>, In<Bit>, In<Bit>), (out, body_len, finished): (Tx<FrameWord32>, Out<U<16>>, Out<Bit>)) {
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
            // Every locally generated NTP reply ends with keep=1100.
            // Carry its mode in a discarded lane after computing the CRC.
            // The final word may remain buffered across the next response.
            let mark = (real_time.get() & compare_t3.get() & !self.error.get()).zext::<32>();
            let rest = mux(n1, f << 24u32, mux(n2, (f << 16u32) | mark, mux(n3, f << 8u32, f)));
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
            // One pulse per accepted, non-aborted frame. Count includes padding,
            // excludes FCS and the wire-only preamble and interframe gap.
            body_len.set(mux((fcs | tail1) & !self.error.get(), count, U::<16>::from(0u8)));
            // A rolled-back frame releases its credit without occupying the wire.
            finished.set(fcs | tail1 | abort);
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
            assume!(!take | word_keep_valid(w.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!take | w.last | Bit::from(w.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!take | !w.err | w.last, "FrameWord32: err only with last");
            check!(!(fcs | tail1) | Bit::from(count >= 60u8), "a complete Ethernet frame is padded to the minimum body length");
            check!(!tail0 | Bit::from(self.n.get() >= 1u8), "partial final data carries at least one valid byte");
            check!(!tail1 | Bit::from(self.n.get() <= 4u8), "remaining FCS bytes fit in a word");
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
