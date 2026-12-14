// SPDX-License-Identifier: Apache-2.0
//! Native32 transmit engine; metadata types are shared with the byte reference.
use super::comp::{mux, Clock, DefaultClock, Reg, Rx, Tx, Unit};
use super::eth_tx::EthHdr;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{lower, with, Trace};

/// EtherType of IPv6.
pub const ET_IPV6: u16 = 0x86DD;
/// Largest payload we send (1500 - 40).
pub const MAX_PAYLOAD: u16 = 1460;

/// One packet to build, supplied once per packet.
pub use super::ipv6_tx::Ip6TxReq;

const IDLE: u8 = 0;
const HDR: u8 = 1;
const PAY: u8 = 2;
const DRAIN: u8 = 3;

#[derive(Trace, Default)]
pub struct Ipv6Tx32 {
    pub st: Reg<U<2>>,
    /// Header bytes sent so far (0..=39).
    pub cnt: Reg<U<6>>,
    /// Payload bytes sent so far.
    pub n: Reg<U<16>>,
    /// Payload length of the packet in progress.
    pub len: Reg<U<16>>,
    /// The request is invalid (`len` 0 or too large): the header is aborted.
    pub bad: Reg<Bit>,
    /// Header image: `ha` bytes 0-7, `hs` source, `hd` destination. Shifted
    /// left by 8 together after each byte sent (`hs`'s top byte moves into
    /// `ha`, `hd`'s into `hs`); the byte to send is the top byte of `ha`.
    pub ha: Reg<U<64>>,
    pub hs: Reg<U<128>>,
    pub hd: Reg<U<128>>,
    // Monitors (check!/cover! only): the header image as built at the request (never shifted).
    pub m_ha: Reg<U<64>>,
    pub m_hs: Reg<U<128>>,
    pub m_hd: Reg<U<128>>,
}

#[lower]
impl Unit<(Rx<Ip6TxReq>, Rx<FrameWord32>), (Tx<EthHdr>, Tx<FrameWord32>)> for Ipv6Tx32 {
    async fn run(
        &mut self,
        (req, payload): (Rx<Ip6TxReq>, Rx<FrameWord32>),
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
            let hs = self.hs.get();
            let hd = self.hd.get();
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
                    ethertype: U::<16>::from(ET_IPV6),
                });
            }
            // Header image from the request: 0x60000000, len, next, hop.
            let image_a = (U::<64>::from(0x6000_0000u32) << 32u32)
                | (r.len.zext::<64>() << 16u32)
                | (r.next.zext::<64>() << 8u32)
                | r.hop.zext::<64>();
            let r_bad = Bit::from(r.len == U::<16>::from(0u16))
                | Bit::from(r.len > U::<16>::from(MAX_PAYLOAD));

            // Header bytes.
            let send_h = is_hdr & room;
            let h_end = Bit::from(cnt == 36);
            let hb = ha.slice::<32, 32>();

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
                take_h ? { m_ha: image_a, m_hs: r.src_ip, m_hd: r.dst_ip },
                take_h ? {
                    st: U::<2>::from(HDR),
                    cnt: U::<6>::from(0u8),
                    n: U::<16>::from(0u16),
                    len: r.len,
                    bad: r_bad,
                    ha: image_a,
                    hs: r.src_ip,
                    hd: r.dst_ip,
                },
                send_h ? {
                    cnt: cnt + U::<6>::from(4u8),
                    ha: (ha << 32u32) | hs.slice::<96, 32>().zext::<64>(),
                    hs: (hs << 32u32) | hd.slice::<96, 32>().zext::<128>(),
                    hd: hd << 32u32,
                },
                send_h & h_end ? st: mux(bad, U::<2>::from(DRAIN), U::<2>::from(PAY)),
                go ? n: n + count,
                go & p_last ? st: mux(pb.last, U::<2>::from(IDLE), U::<2>::from(DRAIN)),
                is_drain & pv & pb.last ? st: U::<2>::from(IDLE),
            });
        }
    }
}
