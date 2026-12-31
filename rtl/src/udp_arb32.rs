// SPDX-License-Identifier: Apache-2.0
//! UDP arbitrators can defer a new upstream poll during a server reservation.
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::stream::Meta;
use super::stream32::FrameWord32;
use super::udp4_tx::UdpTxReq;
use super::udp6_tx::Udp6TxReq;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

const IDLE: u8 = 0;
const PAY: u8 = 1;

/// Arbiter of two `UdpTxReq` sources in front of `udp4_tx`.
#[derive(Trace, Default)]
pub struct UdpArb432 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Granted source (valid in PAY).
    pub gr: Reg<Bit>,
    /// Source granted last (round robin).
    pub rr: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (Rx<UdpTxReq>, Rx<FrameWord32>, Rx<UdpTxReq>, Rx<FrameWord32>, In<Bit>),
        (Tx<UdpTxReq>, Tx<FrameWord32>, Out<U<8>>),
    > for UdpArb432
{
    async fn run(
        &mut self,
        (r0, p0, r1, p1, reserve): (Rx<UdpTxReq>, Rx<FrameWord32>, Rx<UdpTxReq>, Rx<FrameWord32>, In<Bit>),
        (req, payload, poll): (Tx<UdpTxReq>, Tx<FrameWord32>, Out<U<8>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let gr = self.gr.get();
            let rr = self.rr.get();
            let q0 = Bit::from(r0.peek().is_some());
            let q1 = Bit::from(r1.peek().is_some()) & !reserve.get();
            // Source 1 wins when it is alone, or both wait and 0 went last.
            let s1 = q1 & (!q0 | !rr);
            let take = is_idle & (q0 | q1) & req.ready();
            let t0 = take & !s1;
            let t1 = take & s1;
            let _ = r0.recv_if(t0);
            let _ = r1.recv_if(t1);
            let h0 = r0.head();
            let h1 = r1.head();
            // The first complete Ethernet frame follows this UDP grant in
            // about 50 cycles. A signed poll adds 120 AES cycles and a tail.
            let signed = Bit::from(h1.len == crate::ntp_client32::CMAC_LEN);
            let budget = mux(signed, U::<8>::from(192u8), U::<8>::from(64u8));
            poll.set(mux(t1, budget, U::<8>::from(0u8)));
            check!(!(t1 & reserve.get()), "no new upstream poll during a reservation");
            let hsel = UdpTxReq {
                dst_mac: mux(s1, h1.dst_mac, h0.dst_mac),
                dst_ip: mux(s1, h1.dst_ip, h0.dst_ip),
                sport: mux(s1, h1.sport, h0.sport),
                dport: mux(s1, h1.dport, h0.dport),
                len: mux(s1, h1.len, h0.len),
            };
            if take.to_bool() {
                req.send(hsel);
            }

            let b0 = p0.head();
            let b1 = p1.head();
            let v0 = Bit::from(p0.peek().is_some());
            let v1 = Bit::from(p1.peek().is_some());
            let pv = mux(gr, v1, v0);
            let go = is_pay & pv & payload.ready();
            let _ = p0.recv_if(go & !gr);
            let _ = p1.recv_if(go & gr);
            let o_last = mux(gr, b1.last, b0.last);
            let ob = FrameWord32 {
                data: mux(gr, b1.data, b0.data),
                keep: mux(gr, b1.keep, b0.keep),
                last: o_last,
                err: mux(gr, b1.err, b0.err),
            };
            if go.to_bool() {
                payload.send(ob);
            }
            let end = go & o_last;
            // ---- formal properties (orchestrator; docs/formal.md, rows "Flux d'octets", row tx_arb) ----
            check!(!take | is_idle, "a source is granted only between packets");
            check!(
                !go | is_pay,
                "payload bytes are forwarded only inside a granted packet"
            );
            check!(
                !(take & go),
                "a grant and a payload byte never share a cycle"
            );
            check!(!(t0 & t1), "one source granted at a time");
            check!(!take | (q0 | q1), "a grant needs a pending request");
            check!(
                !(take & q0 & q1) | (s1 != rr),
                "both pending: the source not granted last wins (round robin)"
            );
            check!(!(take & q1 & !q0) | s1, "only source 1 pending: it wins");
            check!(!(take & q0 & !q1) | !s1, "only source 0 pending: it wins");
            check!(
                !go | pv,
                "a byte is forwarded only when the granted source offers one"
            );
            check!(
                !end | o_last,
                "the packet ends on the granted source's last byte"
            );
            cover!(take & q0 & q1, "both sources compete");
            cover!(take & s1, "source 1 is granted");
            cover!(end, "a packet is completed");
            cover!(
                is_pay & !payload.ready() & pv,
                "back-pressure inside a packet"
            );

            with!(self <= {
                take ? { st: U::<1>::from(PAY), gr: s1, rr: s1 },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}

/// Arbiter of two `Udp6TxReq` sources in front of `udp6_tx`.
#[derive(Trace, Default)]
pub struct UdpArb632 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Granted source (valid in PAY).
    pub gr: Reg<Bit>,
    /// Source granted last (round robin).
    pub rr: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (
            Rx<Udp6TxReq>,
            Rx<FrameWord32>,
            Rx<Udp6TxReq>,
            Rx<FrameWord32>,
            In<Bit>,
        ),
        (Tx<Udp6TxReq>, Tx<FrameWord32>, Out<U<8>>),
    > for UdpArb632
{
    async fn run(
        &mut self,
        (r0, p0, r1, p1, reserve): (
            Rx<Udp6TxReq>,
            Rx<FrameWord32>,
            Rx<Udp6TxReq>,
            Rx<FrameWord32>,
            In<Bit>,
        ),
        (req, payload, poll): (Tx<Udp6TxReq>, Tx<FrameWord32>, Out<U<8>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let gr = self.gr.get();
            let rr = self.rr.get();
            let q0 = Bit::from(r0.peek().is_some());
            let q1 = Bit::from(r1.peek().is_some()) & !reserve.get();
            let s1 = q1 & (!q0 | !rr);
            let take = is_idle & (q0 | q1) & req.ready();
            let t0 = take & !s1;
            let t1 = take & s1;
            let _ = r0.recv_if(t0);
            let _ = r1.recv_if(t1);
            let h0 = r0.head();
            let h1 = r1.head();
            // The first complete Ethernet frame follows this UDP grant in
            // about 50 cycles. A signed poll adds 120 AES cycles and a tail.
            let signed = Bit::from(h1.len == crate::ntp_client32::CMAC_LEN);
            let budget = mux(signed, U::<8>::from(192u8), U::<8>::from(64u8));
            poll.set(mux(t1, budget, U::<8>::from(0u8)));
            check!(!(t1 & reserve.get()), "no new upstream poll during a reservation");
            let hsel = Udp6TxReq {
                dst_mac: mux(s1, h1.dst_mac, h0.dst_mac),
                dst_ip: mux(s1, h1.dst_ip, h0.dst_ip),
                src_ip: mux(s1, h1.src_ip, h0.src_ip),
                sport: mux(s1, h1.sport, h0.sport),
                dport: mux(s1, h1.dport, h0.dport),
                len: mux(s1, h1.len, h0.len),
            };
            if take.to_bool() {
                req.send(hsel);
            }

            let b0 = p0.head();
            let b1 = p1.head();
            let v0 = Bit::from(p0.peek().is_some());
            let v1 = Bit::from(p1.peek().is_some());
            let pv = mux(gr, v1, v0);
            let go = is_pay & pv & payload.ready();
            let _ = p0.recv_if(go & !gr);
            let _ = p1.recv_if(go & gr);
            let o_last = mux(gr, b1.last, b0.last);
            let ob = FrameWord32 {
                data: mux(gr, b1.data, b0.data),
                keep: mux(gr, b1.keep, b0.keep),
                last: o_last,
                err: mux(gr, b1.err, b0.err),
            };
            if go.to_bool() {
                payload.send(ob);
            }
            let end = go & o_last;
            // ---- formal properties (orchestrator; docs/formal.md, rows "Flux d'octets", row tx_arb) ----
            check!(!take | is_idle, "a source is granted only between packets");
            check!(
                !go | is_pay,
                "payload bytes are forwarded only inside a granted packet"
            );
            check!(
                !(take & go),
                "a grant and a payload byte never share a cycle"
            );
            check!(!(t0 & t1), "one source granted at a time");
            check!(!take | (q0 | q1), "a grant needs a pending request");
            check!(
                !(take & q0 & q1) | (s1 != rr),
                "both pending: the source not granted last wins (round robin)"
            );
            check!(!(take & q1 & !q0) | s1, "only source 1 pending: it wins");
            check!(!(take & q0 & !q1) | !s1, "only source 0 pending: it wins");
            check!(
                !go | pv,
                "a byte is forwarded only when the granted source offers one"
            );
            check!(
                !end | o_last,
                "the packet ends on the granted source's last byte"
            );
            cover!(take & q0 & q1, "both sources compete");
            cover!(take & s1, "source 1 is granted");
            cover!(end, "a packet is completed");
            cover!(
                is_pay & !payload.ready() & pv,
                "back-pressure inside a packet"
            );

            with!(self <= {
                take ? { st: U::<1>::from(PAY), gr: s1, rr: s1 },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}

/// Merge of the two mode-4 (`Meta`, payload) streams of the demultiplexers
/// into the client's single reply input.
#[derive(Trace, Default)]
pub struct MetaArb32 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Granted source (valid in PAY).
    pub gr: Reg<Bit>,
    /// Source granted last (round robin).
    pub rr: Reg<Bit>,
}

#[lower]
impl Unit<(Rx<Meta>, Rx<FrameWord32>, Rx<Meta>, Rx<FrameWord32>), (Tx<Meta>, Tx<FrameWord32>)>
    for MetaArb32
{
    async fn run(
        &mut self,
        (r0, p0, r1, p1): (Rx<Meta>, Rx<FrameWord32>, Rx<Meta>, Rx<FrameWord32>),
        (req, payload): (Tx<Meta>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let gr = self.gr.get();
            let rr = self.rr.get();
            let q0 = Bit::from(r0.peek().is_some());
            let q1 = Bit::from(r1.peek().is_some());
            let s1 = q1 & (!q0 | !rr);
            let take = is_idle & (q0 | q1) & req.ready();
            let t0 = take & !s1;
            let t1 = take & s1;
            let _ = r0.recv_if(t0);
            let _ = r1.recv_if(t1);
            let h0 = r0.head();
            let h1 = r1.head();
            let hsel = Meta {
                family: mux(s1, h1.family, h0.family),
                src: mux(s1, h1.src, h0.src),
                dst: mux(s1, h1.dst, h0.dst),
                sport: mux(s1, h1.sport, h0.sport),
                dport: mux(s1, h1.dport, h0.dport),
                len: mux(s1, h1.len, h0.len),
                eth_src: mux(s1, h1.eth_src, h0.eth_src),
                rx_ts: mux(s1, h1.rx_ts, h0.rx_ts),
                rx_epoch: mux(s1, h1.rx_epoch, h0.rx_epoch),
            };
            if take.to_bool() {
                req.send(hsel);
            }

            let b0 = p0.head();
            let b1 = p1.head();
            let v0 = Bit::from(p0.peek().is_some());
            let v1 = Bit::from(p1.peek().is_some());
            let pv = mux(gr, v1, v0);
            let go = is_pay & pv & payload.ready();
            let _ = p0.recv_if(go & !gr);
            let _ = p1.recv_if(go & gr);
            let o_last = mux(gr, b1.last, b0.last);
            let ob = FrameWord32 {
                data: mux(gr, b1.data, b0.data),
                keep: mux(gr, b1.keep, b0.keep),
                last: o_last,
                err: mux(gr, b1.err, b0.err),
            };
            if go.to_bool() {
                payload.send(ob);
            }
            let end = go & o_last;
            // ---- formal properties (orchestrator; docs/formal.md, rows "Flux d'octets", row tx_arb) ----
            check!(!take | is_idle, "a source is granted only between packets");
            check!(
                !go | is_pay,
                "payload bytes are forwarded only inside a granted packet"
            );
            check!(
                !(take & go),
                "a grant and a payload byte never share a cycle"
            );
            check!(!(t0 & t1), "one source granted at a time");
            check!(!take | (q0 | q1), "a grant needs a pending request");
            check!(
                !(take & q0 & q1) | (s1 != rr),
                "both pending: the source not granted last wins (round robin)"
            );
            check!(!(take & q1 & !q0) | s1, "only source 1 pending: it wins");
            check!(!(take & q0 & !q1) | !s1, "only source 0 pending: it wins");
            check!(
                !go | pv,
                "a byte is forwarded only when the granted source offers one"
            );
            check!(
                !end | o_last,
                "the packet ends on the granted source's last byte"
            );
            cover!(take & q0 & q1, "both sources compete");
            cover!(take & s1, "source 1 is granted");
            cover!(end, "a packet is completed");
            cover!(
                is_pay & !payload.ready() & pv,
                "back-pressure inside a packet"
            );

            with!(self <= {
                take ? { st: U::<1>::from(PAY), gr: s1, rr: s1 },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}
