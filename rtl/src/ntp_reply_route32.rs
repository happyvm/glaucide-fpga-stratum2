// SPDX-License-Identifier: Apache-2.0
//! In the split design, wait for earlier frames to reach the wire calendar
//! before advancing a reply to the word where the server freezes T3.
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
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
    pub signed: Reg<Bit>,
    /// Network cycles left for a previously granted upstream poll.
    pub poll_wait: Reg<U<8>>,
    /// Hold only the reply body so the UDP header grant can still proceed.
    pub delay: Reg<U<8>>,
    /// Finite window to finish an earlier poll and issue the reply.
    pub hold: Reg<U<9>>,
    /// Work admitted at the five competing sources or here, before FCS.
    pub pending: Reg<U<7>>,
    /// Bound a drain even if an older producer stops making progress.
    pub drain: Reg<U<14>>,
}

#[lower]
impl
    Unit<
        (Rx<NtpReplyMeta>, Rx<FrameWord32>, In<U<8>>, In<U<8>>,
            In<Bit>, In<Bit>, In<Bit>, In<Bit>, In<Bit>),
        (
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Out<U<64>>,
            Out<Bit>,
            Out<Bit>,
        ),
    > for NtpReplyRoute32
{
    async fn run(
        &mut self,
        (meta, reply, poll4, poll6, control4, control6, arp, finished, track): (Rx<NtpReplyMeta>, Rx<FrameWord32>, In<U<8>>, In<U<8>>,
            In<Bit>, In<Bit>, In<Bit>, In<Bit>, In<Bit>),
        (req4, pay4, req6, pay6, tx_latency, authenticated, reserve): (
            Tx<UdpTxReq>,
            Tx<FrameWord32>,
            Tx<Udp6TxReq>,
            Tx<FrameWord32>,
            Out<U<64>>,
            Out<Bit>,
            Out<Bit>,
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
            // Only registered state masks the other sources. Include grants
            // made on this very edge without a combinational loop to reserve.
            let tracked = track.get();
            let held = Bit::from(self.hold.get() != 0u8);
            let draining = Bit::from(self.drain.get() != 0u8);
            reserve.set(held | draining);
            let p4 = Bit::from(poll4.get() != 0u8);
            let p6 = Bit::from(poll6.get() != 0u8);
            let other = p4 | p6 | control4.get() | control6.get() | arp.get();
            let pending = self.pending.get();
            let empty = Bit::from(pending == 0u8);
            let want = is_idle & have & room;
            let take = want & (!tracked | (empty & !other));
            let started = p4.zext::<8>() + p6.zext::<8>()
                + control4.get().zext::<8>() + control6.get().zext::<8>()
                + arp.get().zext::<8>() + take.zext::<8>();
            let outstanding = pending.zext::<8>() + started - finished.get().zext::<8>();
            check!(!tracked | !finished.get() | !empty, "only an admitted frame ends");
            check!(!tracked | !outstanding.bit(7), "admission counter does not wrap");
            check!(!tracked | !take | (empty & !other), "no earlier work at reply admission");
            cover!(tracked & draining & take, "a reply follows the last competing FCS");
            cover!(tracked & other & finished.get(), "an ending frame and a new grant coincide");
            let _ = meta.recv_if(take);
            let signed = Bit::from(m.len == crate::ntp_client32::CMAC_LEN);
            // Account for a poll granted on this very edge as well. Capture
            // the delay once, so a stalled or repeated poll cannot extend it.
            let new_poll = mux(poll4.get() > poll6.get(), poll4.get(), poll6.get());
            let prior = self.poll_wait.get();
            let ahead = mux(new_poll > prior, new_poll, prior);
            let setup = mux(signed, U::<9>::from(160u8), U::<9>::from(24u8));
            let delayed = Bit::from(self.delay.get() != 0u8);
            authenticated.set(self.signed.get());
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
            let go = is_pay & bv & proom & !delayed;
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
                take ? { st: U::<1>::from(PAY), fam: m.family, signed: signed, delay: ahead },
                delayed ? delay: self.delay.get() - 1u8,
                poll_wait: mux(ahead == 0u8, U::<8>::from(0u8), ahead - 1u8),
                tracked ? pending: outstanding.slice::<0, 7>(),
                // Give previous owners a chance to drain without new grants.
                // 16383 NET cycles cover two maximum-length wire frames. If
                // stalled longer, reopen for a cycle without losing credits.
                tracked & want & !take & !held & !draining ? drain: U::<14>::from(16383u16),
                draining ? drain: self.drain.get() - 1u8,
                draining & (take | !want) ? drain: U::<14>::from(0u8),
                // The reply is the sole outstanding frame on entry. Reopen
                // after its terminal FCS beat (also on abort), or on timeout.
                // Leave one open cycle before any following drain.
                take & !held ? hold: mux(tracked, U::<9>::from(352u16), ahead.zext::<9>() + setup),
                held ? hold: self.hold.get() - 1u8,
                held & tracked & finished.get() ? hold: U::<9>::from(0u8),
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}
