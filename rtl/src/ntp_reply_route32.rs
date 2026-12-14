// SPDX-License-Identifier: Apache-2.0
//! Word-wide version; packet grants and control policy are unchanged.
use super::comp::{mux, Clock, DefaultClock, Out, Reg, Rx, Tx, Unit};
use super::ntp_server::NtpReplyMeta;
use super::stream32::FrameWord32;
use super::udp4_tx::UdpTxReq;
use super::udp6_tx::Udp6TxReq;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

/// Native idle-path prediction at SYS100/MII25, calibrated with
/// tests/top_native32.rs across eight phases and both address families.
/// External PHY latency is excluded; a different MAC/clock needs recalibration.
pub const TX_LATENCY_PS_V4: u64 = if super::CLOCK_PERIOD_PS == 20000 {
    1_755_000 + 3 * super::CLOCK_PERIOD_PS
} else {
    1_235_000 + 3 * super::CLOCK_PERIOD_PS
};
/// IPv6 adds five header words:50ns at100MHz SYS.
pub const TX_LATENCY_PS_V6: u64 = TX_LATENCY_PS_V4 + 5 * super::CLOCK_PERIOD_PS;

/// Picoseconds to NTP 2^-32 s units, rounded to nearest.
pub const fn ps_to_ntp(ps: u64) -> u64 {
    ((ps as u128 * (1u128 << 32) + 500_000_000_000) / 1_000_000_000_000) as u64
}

/// `tx_latency` of an IPv4 reply in this top, 2^-32 s units.
pub const TX_LATENCY_V4: u64 = ps_to_ntp(TX_LATENCY_PS_V4);
/// `tx_latency` of an IPv6 reply in this top, 2^-32 s units.
pub const TX_LATENCY_V6: u64 = ps_to_ntp(TX_LATENCY_PS_V6);

const IDLE: u8 = 0;
const PAY: u8 = 1;

#[derive(Trace, Default)]
pub struct NtpReplyRoute32 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Family of the reply in progress / of the last meta taken (1 = IPv6).
    pub fam: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (Rx<NtpReplyMeta>, Rx<FrameWord32>),
        (
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Out<U<64>>,
        ),
    > for NtpReplyRoute32
{
    async fn run(
        &mut self,
        (meta, reply): (Rx<NtpReplyMeta>, Rx<FrameWord32>),
        (req4, pay4, req6, pay6, tx_latency): (
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Out<U<64>>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let fam = self.fam.get();
            tx_latency.set(mux(
                fam,
                U::<64>::from(TX_LATENCY_V6),
                U::<64>::from(TX_LATENCY_V4),
            ));

            let m = meta.head();
            let have = Bit::from(meta.peek().is_some());
            let room = mux(m.family, req6.ready(), req4.ready());
            let take = is_idle & have & room;
            let _ = meta.recv_if(take);
            let r4 = UdpTxReq {
                dst_mac: m.dst_mac,
                dst_ip: m.dst_ip.slice::<0, 32>(),
                sport: m.sport,
                dport: m.dport,
                len: m.len,
            };
            let r6 = Udp6TxReq {
                dst_mac: m.dst_mac,
                dst_ip: m.dst_ip,
                src_ip: m.src_ip,
                sport: m.sport,
                dport: m.dport,
                len: m.len,
            };
            if (take & !m.family).to_bool() {
                req4.send(r4);
            }
            if (take & m.family).to_bool() {
                req6.send(r6);
            }

            let b = reply.head();
            let bv = Bit::from(reply.peek().is_some());
            let proom = mux(fam, pay6.ready(), pay4.ready());
            let go = is_pay & bv & proom;
            let _ = reply.recv_if(go);
            if (go & !fam).to_bool() {
                pay4.send(b);
            }
            if (go & fam).to_bool() {
                pay6.send(b);
            }
            let end = go & b.last;
            // ---- formal properties (orchestrator; docs/formal.md, rows "NTP serveur" and "Flux d'octets") ----
            check!(!take | is_idle, "a reply is routed only between replies");
            check!(
                !go | is_pay,
                "reply bytes are forwarded only inside a routed reply"
            );
            check!(!(take & go), "a meta and a reply byte never share a cycle");
            check!(
                !(take & !m.family & !req4.ready()),
                "an IPv4 reply waits for room on the IPv4 request channel"
            );
            check!(
                !(take & m.family & !req6.ready()),
                "an IPv6 reply waits for room on the IPv6 request channel"
            );
            check!(
                !(go & !fam & !pay4.ready()),
                "an IPv4 reply byte waits for room on the IPv4 payload channel"
            );
            check!(
                !(go & fam & !pay6.ready()),
                "an IPv6 reply byte waits for room on the IPv6 payload channel"
            );
            cover!(take & !m.family, "an IPv4 reply is routed");
            cover!(take & m.family, "an IPv6 reply is routed");
            cover!(end & fam, "an IPv6 reply is completed");
            cover!(end & !fam, "an IPv4 reply is completed");
            with!(self <= {
                take ? { st: U::<1>::from(PAY), fam: m.family },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}
