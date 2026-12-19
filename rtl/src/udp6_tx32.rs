// SPDX-License-Identifier: Apache-2.0
//! Native32 transmit engine; metadata types are shared with the byte reference.
use super::comp::{mux, Clock, DefaultClock, Mem, Reg, Rx, Tx, Unit};
use super::csum::{csum_add, udp_csum_final};
use super::fcs32::mask_word;
use super::ipv6_tx::Ip6TxReq;
use super::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use super::udp6_rx::words8_into;
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};

/// Largest payload buffered, in bytes.
pub const MAX_PAYLOAD: usize = 128;
/// Next header value of UDP.
pub const PROTO_UDP: u8 = 17;
/// Hop limit of the packets sent.
pub const HOP_LIMIT: u8 = 64;

/// One datagram to send, supplied once per datagram, before its payload.
pub use super::udp6_tx::Udp6TxReq;

const IDLE: u8 = 0;
const COLLECT: u8 = 1;
const REQ: u8 = 2;
const OUT: u8 = 3;
const SUM: u8 = 4;
const FOLD: u8 = 5;
const FIX: u8 = 6;

#[derive(Trace, Default)]
pub struct Udp6Tx32 {
    /// Payload buffer.
    #[distributed]
    pub mem: Mem<U<32>, 32, DefaultClock>,
    pub st: Reg<U<3>>,
    /// Split final accumulation, end-around carry, and zero-check handling.
    pub finish: Reg<U<32>>,
    pub folded: Reg<U<17>>,
    pub checksum: Reg<U<16>>,
    /// Payload bytes buffered (0..=128).
    pub n: Reg<U<8>>,
    pub len: Reg<U<16>>,
    pub dmac: Reg<U<48>>,
    pub dip: Reg<U<128>>,
    pub sip: Reg<U<128>>,
    pub sport: Reg<U<16>>,
    pub dport: Reg<U<16>>,
    /// Running sum (not folded): source address and ports first, then payload.
    pub acc: Reg<U<32>>,
    /// Sum of the destination address and the constants (see the header).
    pub acc2: Reg<U<32>>,
    pub hi: Reg<U<8>>,
    /// The datagram ends with `err`.
    pub abort: Reg<Bit>,
    /// Header image sport, dport, length, checksum; byte 0 in bits 63:56,
    /// shifted left by 8 after each output byte.
    pub hd: Reg<U<64>>,
    /// Output bytes sent so far (0..=135).
    pub oc: Reg<U<8>>,
}

#[lower]
impl Unit<(Rx<Udp6TxReq>, Rx<FrameWord32>), (Tx<Ip6TxReq>, Tx<FrameWord32>)> for Udp6Tx32 {
    async fn run(
        &mut self,
        (req, payload): (Rx<Udp6TxReq>, Rx<FrameWord32>),
        (ip_req, ip_payload): (Tx<Ip6TxReq>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let n = self.n.get();
            let acc = self.acc.get();
            let oc = self.oc.get();
            let is_idle = Bit::from(st == IDLE);
            let is_coll = Bit::from(st == COLLECT);
            let is_req = Bit::from(st == REQ);
            let is_out = Bit::from(st == OUT);

            // Idle: take a request, seed the two sums.
            let r = req.head();
            let take_r = is_idle & Bit::from(req.peek().is_some());
            let _ = req.recv_if(take_r);
            // Balanced (task T5.3): the same integer as the chain.
            let seed_a = words8_into(csum_add(r.sport.zext::<32>(), r.dport), r.src_ip);
            let seed_b = words8_into(U::<32>::from(PROTO_UDP as u32 + 16), r.dst_ip);

            // Collect: take every byte, buffer up to 128.
            let pv = Bit::from(payload.peek().is_some());
            let b = payload.head();
            let take_p = is_coll & pv;
            let _ = payload.recv_if(take_p);
            let full = Bit::from(n == U::<8>::from(128u8));
            let wr = take_p & !full;
            let count = word_bytes(b.keep).zext::<8>();
            let masked = mask_word(b.data, b.keep);
            let next =
                acc + masked.slice::<16, 16>().zext::<32>() + masked.slice::<0, 16>().zext::<32>();
            let mism = Bit::from(self.len.get() != n.zext::<16>() + count.zext::<16>());

            // Request: the checksum is final after the sum of both
            // accumulators and 2 n (the length counted twice), and a fold.
            let tot = n.zext::<16>() + U::<16>::from(8u16);
            let cks = (acc + self.acc2.get()) + (n.zext::<32>() << 1u32);
            let f = self.finish.get();
            let fold = f.slice::<0, 16>().zext::<17>() + f.slice::<16, 16>().zext::<17>();
            let folded = self.folded.get();
            let ck = udp_csum_final(!(folded.slice::<0, 16>() + folded.bit(16).zext::<16>()));
            let send_q = is_req & ip_req.ready();
            if send_q.to_bool() {
                ip_req.send(Ip6TxReq {
                    dst_mac: self.dmac.get(),
                    dst_ip: self.dip.get(),
                    src_ip: self.sip.get(),
                    next: U::<8>::from(PROTO_UDP),
                    len: tot,
                    hop: U::<8>::from(HOP_LIMIT),
                });
            }

            // Output: 8 header bytes, then the buffer.
            let send_o = is_out & ip_payload.ready();
            let in_hdr = Bit::from(oc < U::<8>::from(8u8));
            let pb = self.mem.read((oc - U::<8>::from(8u8)).slice::<2, 5>());
            let o_last = !in_hdr & Bit::from(oc + 4u8 >= n + 8u8);
            let remaining = (n + 8u8 - oc).slice::<0, 3>();
            if send_o.to_bool() {
                ip_payload.send(FrameWord32 {
                    data: mux(in_hdr, self.hd.get().slice::<32, 32>(), pb),
                    keep: mux(o_last, word_keep(remaining), U::<4>::from(15u8)),
                    last: o_last,
                    err: o_last & self.abort.get(),
                });
            }

            assume!(!take_p | word_keep_valid(b.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!take_p | b.last | Bit::from(b.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!take_p | !b.err | b.last, "FrameWord32: err only with last");
            check!(Bit::from(n <= 128u8), "UDP6 payload never exceeds the store-and-forward buffer");
            check!(!send_q | Bit::from(tot == n.zext::<16>() + 8u8), "UDP6 length includes its eight-byte header");
            check!(!send_q | Bit::from(self.checksum.get() != 0u8), "UDP6 never transmits an absent checksum");
            check!(!is_out | (Bit::from(oc < n + 8u8) & Bit::from((oc & 3u8) == 0u8)), "UDP6 output offset is aligned and within the datagram");
            check!(!(send_o & o_last) | !in_hdr, "UDP6 final beat belongs to the payload");
            cover!(send_o & o_last & !self.abort.get(), "UDP6 datagram is emitted complete");
            cover!(send_o & o_last & self.abort.get(), "UDP6 invalid payload aborts output");
            with!(self <= {
                take_r ? {
                    st: U::<3>::from(COLLECT),
                    n: U::<8>::from(0u8),
                    len: r.len,
                    dmac: r.dst_mac,
                    dip: r.dst_ip,
                    sip: r.src_ip,
                    sport: r.sport,
                    dport: r.dport,
                    acc: seed_a,
                    acc2: seed_b,
                    abort: Bit::Zero,
                },
                take_p ? hi: b.data.slice::<24,8>(),
                wr ? {
                    mem.at(n.slice::<2, 5>()): masked,
                    n: n + count,
                    acc: next,
                },
                take_p & full ? abort: Bit::One,
                take_p & b.last ? {
                    st: U::<3>::from(SUM),
                    abort: self.abort.get() | full | b.err | mism,
                },
                Bit::from(st == SUM) ? { finish: cks, st: U::<3>::from(FOLD) },
                Bit::from(st == FOLD) ? { folded: fold, st: U::<3>::from(FIX) },
                Bit::from(st == FIX) ? { checksum: ck, st: U::<3>::from(REQ) },
                send_q ? {
                    st: U::<3>::from(OUT),
                    oc: U::<8>::from(0u8),
                    hd: (self.sport.get().zext::<64>() << 48u32)
                        | (self.dport.get().zext::<64>() << 32u32)
                        | (tot.zext::<64>() << 16u32)
                        | self.checksum.get().zext::<64>(),
                },
                send_o ? {
                    oc: oc + U::<8>::from(4u8),
                    hd: self.hd.get() << 32u32,
                },
                send_o & o_last ? st: U::<3>::from(IDLE),
            });
        }
    }
}
