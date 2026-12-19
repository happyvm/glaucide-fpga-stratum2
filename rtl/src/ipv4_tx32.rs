// SPDX-License-Identifier: Apache-2.0
//! Native32 transmit engine; metadata types are shared with the byte reference.
use super::comp::{mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::csum::{csum_add, csum_fold};
use super::eth_tx::EthHdr;
use super::stream32::{word_bytes, word_keep, word_keep_valid, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};

/// EtherType of IPv4.
pub const ET_IPV4: u16 = 0x0800;
/// Time to live of every packet we send.
pub const TTL: u8 = 64;

/// One packet to build, supplied once per packet.
pub use super::ipv4_tx::IpTxReq;

/// Header checksum of an IPv4 header with version 4, IHL 5, DSCP 0, identification 0,
/// flags DF, TTL [`TTL`], source `ip`, destination `dst`, `total` = total length:
/// the complement of the folded one's complement sum of the ten 16-bit words with
/// the checksum field at zero (RFC 791, RFC 1071). Pure function, proved against
/// the RFC 1071 verification form by `ipv4_hdr_equiv` (formal).
#[lower]
pub fn ipv4_hdr_cksum(ip: U<32>, dst: U<32>, proto: U<8>, total: U<16>) -> U<16> {
    let w_ver = U::<16>::from(0x4500u16);
    let w_df = U::<16>::from(0x4000u16);
    let w_ttl = U::<16>::from((TTL as u16) << 8) | proto.zext::<16>();
    let s0 = csum_add(U::<32>::from(0u32), w_ver);
    let s1 = csum_add(s0, total);
    let s2 = csum_add(s1, w_df);
    let s3 = csum_add(s2, w_ttl);
    let s4 = csum_add(s3, ip.slice::<16, 16>());
    let s5 = csum_add(s4, ip.slice::<0, 16>());
    let s6 = csum_add(s5, dst.slice::<16, 16>());
    let s7 = csum_add(s6, dst.slice::<0, 16>());
    !csum_fold(s7)
}

const IDLE: u8 = 0;
const HDR: u8 = 1;
const PAY: u8 = 2;
const DRAIN: u8 = 3;

#[derive(Trace, Default)]
pub struct Ipv4Tx32 {
    pub st: Reg<U<2>>,
    /// Header bytes sent so far (0..=19).
    pub cnt: Reg<U<5>>,
    /// Payload bytes sent so far.
    pub n: Reg<U<16>>,
    /// Payload length of the packet in progress.
    pub len: Reg<U<16>>,
    /// The request is invalid (`len` 0 or too large): the header is aborted.
    pub bad: Reg<Bit>,
    /// Header bytes 0-15 and 16-19 (`ha` byte 0 in bits 127:120), shifted left
    /// by 8 together after each byte sent (`hb`'s top byte moves into `ha`).
    pub ha: Reg<U<128>>,
    pub hb: Reg<U<32>>,
    // Monitors (check!/cover! only): the header image as built at the request (never shifted).
    pub m_ha: Reg<U<128>>,
    pub m_hb: Reg<U<32>>,
}

#[lower]
impl Unit<(Rx<IpTxReq>, Rx<FrameWord32>, In<U<32>>), (Tx<EthHdr>, Tx<FrameWord32>)> for Ipv4Tx32 {
    async fn run(
        &mut self,
        (req, payload, local_ip): (Rx<IpTxReq>, Rx<FrameWord32>, In<U<32>>),
        (hdr, out): (Tx<EthHdr>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let cnt = self.cnt.get();
            let n = self.n.get();
            let len = self.len.get();
            let bad = self.bad.get();
            let ha = self.ha.get();
            let hb_r = self.hb.get();
            let is_idle = Bit::from(st == IDLE);
            let is_hdr = Bit::from(st == HDR);
            let is_pay = Bit::from(st == PAY);
            let is_drain = Bit::from(st == DRAIN);
            let room = out.ready();

            // A request is taken together with sending its `hdr`.
            let r = req.head();
            let take_h = is_idle & Bit::from(req.peek().is_some()) & hdr.ready();
            let _ = req.recv_if(take_h);
            if take_h.to_bool() {
                hdr.send(EthHdr {
                    dst: r.dst_mac,
                    ethertype: U::<16>::from(ET_IPV4),
                });
            }
            // Header image and checksum, from the request and `local_ip`.
            let ip = local_ip.get();
            let total = r.len + U::<16>::from(20u16);
            let w_ver = U::<16>::from(0x4500u16);
            let w_df = U::<16>::from(0x4000u16);
            let w_ttl = U::<16>::from((TTL as u16) << 8) | r.proto.zext::<16>();
            let ck = ipv4_hdr_cksum(ip, r.dst_ip, r.proto, total);
            let image_a = (w_ver.zext::<128>() << 112u32)
                | (total.zext::<128>() << 96u32)
                | (w_df.zext::<128>() << 64u32)
                | (w_ttl.zext::<128>() << 48u32)
                | (ck.zext::<128>() << 32u32)
                | ip.zext::<128>();
            let r_bad = Bit::from(r.len == U::<16>::from(0u16))
                | Bit::from(r.len > U::<16>::from(0xFFEBu16));

            // Header bytes.
            let send_h = is_hdr & room;
            let h_end = Bit::from(cnt == 16);
            let hb = ha.slice::<96, 32>();

            // Payload bytes.
            let pb = payload.head();
            let pv = Bit::from(payload.peek().is_some());
            let go = is_pay & pv & room;
            let _ = payload.recv_if(go | (is_drain & pv));
            let count = word_bytes(pb.keep).zext::<16>();
            let end_len = Bit::from(n + count >= len);
            let clipped = Bit::from(n + count > len);
            let p_last = pb.last | end_len;
            let p_err = (pb.last & pb.err) | (pb.last ^ end_len) | clipped;

            let data = mux(send_h, hb, pb.data);
            let last = (send_h & h_end & bad) | (go & p_last);
            let err = (send_h & h_end & bad) | (go & p_err);
            // The input contract comes from the word stream producer.
            assume!(!pv | word_keep_valid(pb.keep), "FrameWord32: keep is contiguous and nonempty");
            assume!(!pv | pb.last | Bit::from(pb.keep == 15u8), "FrameWord32: partial only with last");
            assume!(!pv | !pb.err | pb.last, "FrameWord32: err only with last");
            let expected_header = mux(cnt == 0u8, self.m_ha.get().slice::<96, 32>(), mux(cnt == 4u8, self.m_ha.get().slice::<64, 32>(), mux(cnt == 8u8, self.m_ha.get().slice::<32, 32>(), mux(cnt == 12u8, self.m_ha.get().slice::<0, 32>(), self.m_hb.get()))));
            check!(!is_hdr | (Bit::from(cnt < 20u8) & Bit::from((cnt & 3u8) == 0u8)), "IPv4 header position is aligned and bounded");
            check!(!send_h | Bit::from(hb == expected_header), "IPv4 emitted header matches the captured request image");
            check!(!is_pay | Bit::from(n < len), "IPv4 forwarding has bytes remaining");
            check!(!go | !p_last | p_err | (Bit::from(n + count == len) & pb.last & !pb.err), "IPv4 good final beat has exactly the declared length");
            check!(!go | !clipped | (p_last & p_err), "IPv4 overlong input is explicitly aborted");
            check!(!err | last, "FrameWord32: err only with last");
            cover!(go & p_last & !p_err, "IPv4 packet is transmitted complete");
            cover!(go & p_last & p_err, "IPv4 payload length or error aborts a packet");
            cover!(is_drain & pv & pb.last, "IPv4 drains a rejected packet before continuing");
            if (send_h | go).to_bool() {
                let keep = mux(
                    send_h,
                    U::<4>::from(15u8),
                    mux(clipped, word_keep((len - n).slice::<0, 3>()), pb.keep),
                );
                out.send(FrameWord32 {
                    data,
                    keep,
                    last,
                    err,
                });
            }

            with!(self <= {
                take_h ? { m_ha: image_a, m_hb: r.dst_ip },
                take_h ? {
                    st: U::<2>::from(HDR),
                    cnt: U::<5>::from(0u8),
                    n: U::<16>::from(0u16),
                    len: r.len,
                    bad: r_bad,
                    ha: image_a,
                    hb: r.dst_ip,
                },
                send_h ? {
                    cnt: cnt + U::<5>::from(4u8),
                    ha: (ha << 32u32) | hb_r.zext::<128>(),
                    hb: hb_r << 32u32,
                },
                send_h & h_end ? st: mux(bad, U::<2>::from(DRAIN), U::<2>::from(PAY)),
                go ? n: n + count,
                go & p_last ? st: mux(pb.last, U::<2>::from(IDLE), U::<2>::from(DRAIN)),
                is_drain & pv & pb.last ? st: U::<2>::from(IDLE),
            });
        }
    }
}
