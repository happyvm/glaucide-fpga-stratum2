// SPDX-License-Identifier: Apache-2.0
//! Word-wide round robin. A reservation masks new control requests only.
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::ipv4_tx::IpTxReq;
use super::ipv6_tx::Ip6TxReq;
use super::stream32::FrameWord32;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

const IDLE: u8 = 0;
const PAY: u8 = 1;

/// Arbiter of two IPv4 request sources in front of `ipv4_tx`.
#[derive(Trace, Default)]
pub struct IpArb432 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Granted source (valid in PAY).
    pub gr: Reg<Bit>,
    /// Source granted last (round robin).
    pub rr: Reg<Bit>,
    /// The head saw an opening but has not transferred yet.
    pub deferred: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (Rx<IpTxReq>, Rx<FrameWord32>, Rx<IpTxReq>, Rx<FrameWord32>, In<Bit>),
        (Tx<IpTxReq>, Tx<FrameWord32>, Out<Bit>),
    > for IpArb432
{
    async fn run(
        &mut self,
        (r0, p0, r1, p1, reserve): (Rx<IpTxReq>, Rx<FrameWord32>, Rx<IpTxReq>, Rx<FrameWord32>, In<Bit>),
        (req, payload, control): (Tx<IpTxReq>, Tx<FrameWord32>, Out<Bit>),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let gr = self.gr.get();
            let rr = self.rr.get();
            // Keep exactly this offer eligible across the next drain, even
            // if the previous payload still owned the port at reopening.
            let deferred = self.deferred.get();
            let q0 = Bit::from(r0.peek().is_some()) & (!reserve.get() | deferred);
            let q1 = Bit::from(r1.peek().is_some());
            // Source 1 wins when it is alone, or both wait and 0 went last.
            let s1 = q1 & (!q0 | !rr);
            let take = is_idle & (q0 | q1) & req.ready();
            let t0 = take & !s1;
            let t1 = take & s1;
            // UDP work was already counted at its source.
            control.set(t0);
            let _ = r0.recv_if(t0);
            let _ = r1.recv_if(t1);
            let h0 = r0.head();
            let h1 = r1.head();
            let hsel = IpTxReq {
                dst_mac: mux(s1, h1.dst_mac, h0.dst_mac),
                dst_ip: mux(s1, h1.dst_ip, h0.dst_ip),
                proto: mux(s1, h1.proto, h0.proto),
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
            check!(!(t0 & reserve.get()) | deferred, "only an earlier control offer can finish during a reservation");
            cover!(t0 & reserve.get(), "a deferred control offer transfers during drain");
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
                deferred: q0 & !t0,
                take ? { st: U::<1>::from(PAY), gr: s1, rr: s1 },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}

/// Arbiter of two IPv6 request sources in front of `ipv6_tx`.
#[derive(Trace, Default)]
pub struct IpArb632 {
    /// IDLE or PAY.
    pub st: Reg<U<1>>,
    /// Granted source (valid in PAY).
    pub gr: Reg<Bit>,
    /// Source granted last (round robin).
    pub rr: Reg<Bit>,
    /// The head saw an opening but has not transferred yet.
    pub deferred: Reg<Bit>,
}

#[lower]
impl
    Unit<
        (Rx<Ip6TxReq>, Rx<FrameWord32>, Rx<Ip6TxReq>, Rx<FrameWord32>, In<Bit>),
        (Tx<Ip6TxReq>, Tx<FrameWord32>, Out<Bit>),
    > for IpArb632
{
    async fn run(
        &mut self,
        (r0, p0, r1, p1, reserve): (Rx<Ip6TxReq>, Rx<FrameWord32>, Rx<Ip6TxReq>, Rx<FrameWord32>, In<Bit>),
        (req, payload, control): (Tx<Ip6TxReq>, Tx<FrameWord32>, Out<Bit>),
    ) {
        loop {
            DefaultClock::rising().await;
            let is_idle = Bit::from(self.st.get() == IDLE);
            let is_pay = Bit::from(self.st.get() == PAY);
            let gr = self.gr.get();
            let rr = self.rr.get();
            // Keep exactly this offer eligible across the next drain, even
            // if the previous payload still owned the port at reopening.
            let deferred = self.deferred.get();
            let q0 = Bit::from(r0.peek().is_some()) & (!reserve.get() | deferred);
            let q1 = Bit::from(r1.peek().is_some());
            let s1 = q1 & (!q0 | !rr);
            let take = is_idle & (q0 | q1) & req.ready();
            let t0 = take & !s1;
            let t1 = take & s1;
            // UDP work was already counted at its source.
            control.set(t0);
            let _ = r0.recv_if(t0);
            let _ = r1.recv_if(t1);
            let h0 = r0.head();
            let h1 = r1.head();
            let hsel = Ip6TxReq {
                dst_mac: mux(s1, h1.dst_mac, h0.dst_mac),
                dst_ip: mux(s1, h1.dst_ip, h0.dst_ip),
                src_ip: mux(s1, h1.src_ip, h0.src_ip),
                next: mux(s1, h1.next, h0.next),
                len: mux(s1, h1.len, h0.len),
                hop: mux(s1, h1.hop, h0.hop),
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
            check!(!(t0 & reserve.get()) | deferred, "only an earlier control offer can finish during a reservation");
            cover!(t0 & reserve.get(), "a deferred control offer transfers during drain");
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
                deferred: q0 & !t0,
                take ? { st: U::<1>::from(PAY), gr: s1, rr: s1 },
                end ? st: U::<1>::from(IDLE),
            });
        }
    }
}
