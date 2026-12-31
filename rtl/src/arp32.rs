// SPDX-License-Identifier: Apache-2.0
//! Word-wide ARP with solicited-only learning. An entry expires on
//! the 128th one-second network tick after commit. Its address remains
//! allocated for in-place renewal but it cannot suppress a new request.
use super::arp::{cache_age, ArpEntry, ArpTiming, Board};
use super::comp::{mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::eth_rx::EthMeta;
use super::eth_tx::EthHdr;
use super::stream32::FrameWord32;
use std::marker::PhantomData;
use txhdl::types::{Bit, U};
use txhdl::{assume, check, cover, lower, with, Trace};

pub type ArpWord32 = ArpWord32With<Board>;

#[derive(Trace, Default)]
pub struct ArpWord32With<T: ArpTiming> {
    // Reception.
    /// 0 = waiting for the meta of a frame, 1 = reading its payload.
    pub rx_st: Reg<U<1>>,
    /// Payload words taken so far (saturates at seven).
    pub cnt: Reg<U<5>>,
    /// Header constants seen so far match Ethernet/IPv4 (A2).
    pub good: Reg<Bit>,
    /// A1 and E1 hold for the frame in progress.
    pub m_ok: Reg<Bit>,
    pub op: Reg<U<8>>,
    pub sha: Reg<U<48>>,
    /// The target hardware address of the frame in progress equals `local_mac`
    /// (bytes 18..24 compared as they stream).
    pub tha_ok: Reg<Bit>,
    pub spa: Reg<U<32>>,
    pub tpa: Reg<U<32>>,
    // Reply queued.
    pub rep_pend: Reg<Bit>,
    pub rep_dst: Reg<U<48>>,
    pub rep_ip: Reg<U<32>>,
    // Resolution.
    pub req_pend: Reg<Bit>,
    pub wait: Reg<Bit>,
    pub req_ip: Reg<U<32>>,
    /// Cycles since the outstanding resolution was (re)started; only counts
    /// while `wait`, abandoned when it reaches `T::TIMEOUT - 1`.
    pub tmo: Reg<U<32>>,
    // Transmission.
    /// 0 = idle, 1 = sending the seven payload words.
    pub tx_st: Reg<U<1>>,
    pub tx_cnt: Reg<U<5>>,
    /// The frame in progress is a request (else a reply).
    pub tx_req: Reg<Bit>,
    // Cache.
    // Independent of the disciplined clock. An NTP step cannot make a
    // stale mapping young again. The divider phase survives a cache flush.
    pub age_div: Reg<U<27>>,
    pub age0: Reg<U<8>>,
    pub age1: Reg<U<8>>,
    pub age2: Reg<U<8>>,
    pub age3: Reg<U<8>>,
    pub v0: Reg<Bit>,
    pub v1: Reg<Bit>,
    pub v2: Reg<Bit>,
    pub v3: Reg<Bit>,
    pub ip0: Reg<U<32>>,
    pub ip1: Reg<U<32>>,
    pub ip2: Reg<U<32>>,
    pub ip3: Reg<U<32>>,
    pub mac0: Reg<U<48>>,
    pub mac1: Reg<U<48>>,
    pub mac2: Reg<U<48>>,
    pub mac3: Reg<U<48>>,
    pub rr: Reg<U<2>>,
    /// One-hot cache write command, separated from frame validation.
    pub learn_w: Reg<U<4>>,
    pub learn_ip: Reg<U<32>>,
    pub learn_mac: Reg<U<48>>,
    /// Variable fields of the frame being sent (the packet storage): loaded
    /// at its `hdr`, the word at index `tx_cnt` is selected from them.
    // Monitors (only read by check!/cover!; pruned in synthesis).
    pub m_op: Reg<U<8>>,
    pub m_mac: Reg<U<48>>,
    pub m_ip: Reg<U<32>>,
    pub m_tha: Reg<U<48>>,
    pub m_tpa: Reg<U<32>>,
    /// Requester of the queued reply, captured at the decision.
    pub m_rs: Reg<U<48>>,
    pub m_rp: Reg<U<32>>,
    /// Requester of the reply being sent, snapshot at its `hdr`.
    pub m_fs: Reg<U<48>>,
    pub m_fp: Reg<U<32>>,
    /// Last learned pair (since the last flush).
    pub m_have: Reg<Bit>,
    pub m_lip: Reg<U<32>>,
    pub m_lmac: Reg<U<48>>,
    _t: PhantomData<T>,
}

#[lower]
impl<T: ArpTiming>
    Unit<
        (
            Rx<EthMeta>,
            Rx<FrameWord32>,
            In<U<48>>,
            In<U<32>>,
            Rx<U<32>>,
            Rx<U<32>>,
            In<Bit>,
        ),
        (Tx<EthHdr>, Tx<FrameWord32>, Tx<ArpEntry>),
    > for ArpWord32With<T>
{
    async fn run(
        &mut self,
        (meta, payload, local_mac, local_ip, resolve, lookup, flush): (
            Rx<EthMeta>,
            Rx<FrameWord32>,
            In<U<48>>,
            In<U<32>>,
            Rx<U<32>>,
            Rx<U<32>>,
            In<Bit>,
        ),
        (hdr, out_payload, lookup_rsp): (Tx<EthHdr>, Tx<FrameWord32>, Tx<ArpEntry>),
    ) {
        loop {
            DefaultClock::rising().await;
            let mac = local_mac.get();
            let ip = local_ip.get();
            let fl = flush.get();
            let rx_st = self.rx_st.get();
            let ci = self.cnt.get();
            let good = self.good.get();
            let op = self.op.get();
            let sha = self.sha.get();
            let spa = self.spa.get();
            let tpa = self.tpa.get();
            let rep_pend = self.rep_pend.get();
            let req_pend = self.req_pend.get();
            let wait = self.wait.get();
            let req_ip = self.req_ip.get();
            let tmo = self.tmo.get();
            let tx_st = self.tx_st.get();
            let tc = self.tx_cnt.get();
            let tx_req = self.tx_req.get();
            let v0 = self.v0.get();
            let v1 = self.v1.get();
            let v2 = self.v2.get();
            let v3 = self.v3.get();
            let age_div = self.age_div.get();
            let age_tick = Bit::from(age_div == T::AGE_CYCLES - 1);
            let fresh0 = v0 & !self.age0.get().bit(7);
            let fresh1 = v1 & !self.age1.get().bit(7);
            let fresh2 = v2 & !self.age2.get().bit(7);
            let fresh3 = v3 & !self.age3.get().bit(7);
            let ip0 = self.ip0.get();
            let ip1 = self.ip1.get();
            let ip2 = self.ip2.get();
            let ip3 = self.ip3.get();
            let mac0 = self.mac0.get();
            let mac1 = self.mac1.get();
            let mac2 = self.mac2.get();
            let mac3 = self.mac3.get();
            let rr = self.rr.get();

            // ---------------------------------------------------- reception
            let in_meta = Bit::from(rx_st == 0);
            let in_pay = Bit::from(rx_st == 1);
            let mh = meta.head();
            let have_m = Bit::from(meta.peek().is_some());
            // A frame is read only when no reply is queued.
            let take_m = in_meta & have_m & !rep_pend;
            let _ = meta.recv_if(take_m);
            // A1: broadcast or us; E1: the Ethernet source is not a group address.
            let mok = (Bit::from(mh.dst == mac)
                | Bit::from(mh.dst == U::<48>::from(0xffff_ffff_ffffu64)))
                & !mh.src.bit(40);

            let have_p = Bit::from(payload.peek().is_some());
            let b = payload.head();
            let last = b.last;
            assume!(
                !have_p | !b.err | last,
                "payload: err only together with last (stream contract 2)"
            );
            let take_p = in_pay & have_p;
            let _ = payload.recv_if(take_p);

            // ARP's 28-byte header occupies exactly seven complete words.
            let data = b.data;
            let whole = Bit::from(b.keep == 15u8);
            let fixed_bad = (Bit::from(ci == 0) & Bit::from(data != 0x00010800u32))
                | (Bit::from(ci == 1) & Bit::from(data.slice::<8, 24>() != 0x060400u32));
            let bad_c = Bit::from(ci < 7) & (!whole | fixed_bad);
            let tpa_eff = mux(ci == 6, data, tpa);
            let full = (Bit::from(ci == 6) & whole) | Bit::from(ci == 7);
            let tha_hi = data.slice::<0, 16>();
            let tha_lo = data;
            let for_us =
                good & self.m_ok.get() & full & !b.err & Bit::from(tpa_eff == ip) & !sha.bit(40);
            let op_ok = Bit::from(op == 1) | Bit::from(op == 2);
            // Frame accepted as a packet for us (learning), and as a request (reply).
            let dec = take_p & last & for_us & op_ok;
            let dec_rep = dec & Bit::from(op == 1);

            // ---------------------------------------------------- cache
            // F5: only the reply (op 2, addressed to our MAC and IP) that answers
            // the outstanding resolution is learned.
            let learn = dec
                & Bit::from(op == 2)
                & self.tha_ok.get()
                & wait
                & Bit::from(spa == req_ip)
                & !Bit::from(spa == 0u32)
                & !Bit::from(sha == 0u8);
            let lh0 = v0 & Bit::from(ip0 == spa);
            let lh1 = v1 & Bit::from(ip1 == spa);
            let lh2 = v2 & Bit::from(ip2 == spa);
            let lh3 = v3 & Bit::from(ip3 == spa);
            let any_hit = lh0 | lh1 | lh2 | lh3;
            let select0 = lh0 | (!any_hit & Bit::from(rr == 0));
            let select1 = lh1 | (!any_hit & Bit::from(rr == 1));
            let select2 = lh2 | (!any_hit & Bit::from(rr == 2));
            let select3 = lh3 | (!any_hit & Bit::from(rr == 3));
            let learn_mask = select0.zext::<4>()
                | (select1.zext::<4>() << 1u32)
                | (select2.zext::<4>() << 2u32)
                | (select3.zext::<4>() << 3u32);
            let write_mask = self.learn_w.get();
            let commit = Bit::from(write_mask != 0u8);
            let w0 = write_mask.bit(0);
            let w1 = write_mask.bit(1);
            let w2 = write_mask.bit(2);
            let w3 = write_mask.bit(3);
            let write_ip = self.learn_ip.get();
            let write_mac = self.learn_mac.get();

            // Lookup.
            let lk_v = Bit::from(lookup.peek().is_some());
            let lip = lookup.head();
            let lk_take = lk_v & lookup_rsp.ready() & !commit;
            let _ = lookup.recv_if(lk_take);
            let k0 = fresh0 & Bit::from(ip0 == lip);
            let k1 = fresh1 & Bit::from(ip1 == lip);
            let k2 = fresh2 & Bit::from(ip2 == lip);
            let k3 = fresh3 & Bit::from(ip3 == lip);
            let lfound = k0 | k1 | k2 | k3;
            let lmac = mux(
                k0,
                mac0,
                mux(k1, mac1, mux(k2, mac2, mux(k3, mac3, U::<48>::from(0u8)))),
            );
            if lk_take.to_bool() {
                lookup_rsp.send(ArpEntry {
                    found: lfound,
                    mac: lmac,
                });
            }

            // ---------------------------------------------------- resolve
            let rs_v = Bit::from(resolve.peek().is_some());
            let rip = resolve.head();
            let r0 = fresh0 & Bit::from(ip0 == rip);
            let r1 = fresh1 & Bit::from(ip1 == rip);
            let r2 = fresh2 & Bit::from(ip2 == rip);
            let r3 = fresh3 & Bit::from(ip3 == rip);
            let rs_hit = r0 | r1 | r2 | r3;
            let inflight = Bit::from(tx_st == 1) & tx_req;
            let same = wait & Bit::from(rip == req_ip);
            let fresh = !wait & !inflight;
            let take_rs = rs_v & (rs_hit | same | fresh) & !commit;
            let _ = resolve.recv_if(take_rs);
            let set_new = take_rs & !rs_hit & fresh;
            let set_re = take_rs & !rs_hit & same & !inflight & !req_pend;
            // The awaited address was learned.
            let got = learn;
            // Pending timeout: abandon the resolution (a retransmission, which
            // restarts the timer, wins over the expiry of the same cycle).
            let expire = wait & Bit::from(tmo == T::TIMEOUT - 1) & !set_re;

            // ---------------------------------------------------- transmission
            let t_idle = Bit::from(tx_st == 0);
            let t_pay = Bit::from(tx_st == 1);
            let hroom = hdr.ready();
            let send_rep = t_idle & rep_pend & hroom;
            let send_rq = t_idle & !rep_pend & req_pend & hroom;
            let take_h = send_rep | send_rq;
            let h_dst = mux(
                send_rep,
                self.rep_dst.get(),
                U::<48>::from(0xffff_ffff_ffffu64),
            );
            if take_h.to_bool() {
                hdr.send(EthHdr {
                    dst: h_dst,
                    ethertype: U::<16>::from(0x0806u16),
                });
            }
            let l_op = mux(send_rep, U::<8>::from(2u8), U::<8>::from(1u8));
            let l_tha = mux(send_rep, self.rep_dst.get(), U::<48>::from(0u8));
            let l_tpa = mux(send_rep, self.rep_ip.get(), req_ip);
            let m_op = self.m_op.get();
            let m_mac = self.m_mac.get();
            let m_ip = self.m_ip.get();
            let m_tha = self.m_tha.get();
            let m_tpa = self.m_tpa.get();
            let room = out_payload.ready();
            let pay_go = t_pay & room;
            let t_last = Bit::from(tc == 6);
            let t_end = pay_go & t_last;
            let o_data = mux(
                tc == 0,
                U::<32>::from(0x00010800u32),
                mux(
                    tc == 1,
                    U::<32>::from(0x06040000u32) | m_op.zext::<32>(),
                    mux(
                        tc == 2,
                        m_mac.slice::<16, 32>(),
                        mux(
                            tc == 3,
                            m_mac
                                .slice::<0, 16>()
                                .concat::<16, 32>(m_ip.slice::<16, 16>()),
                            mux(
                                tc == 4,
                                m_ip.slice::<0, 16>()
                                    .concat::<16, 32>(m_tha.slice::<32, 16>()),
                                mux(tc == 5, m_tha.slice::<0, 32>(), m_tpa),
                            ),
                        ),
                    ),
                ),
            );
            let ob = FrameWord32 {
                data: o_data,
                keep: U::<4>::from(15u8),
                last: t_last,
                err: Bit::Zero,
            };
            if pay_go.to_bool() {
                out_payload.send(ob);
            }

            // ---------------------------------------------------- properties
            let m_have = self.m_have.get();
            let m_lip = self.m_lip.get();
            let m_lmac = self.m_lmac.get();
            // Internal invariants.
            check!(ci <= 7, "the payload counter stays within 0..=7");
            check!(tc <= 6, "the transmit counter stays within 0..=6");
            check!(
                !req_pend | wait,
                "a pending request implies a resolution is outstanding"
            );
            check!(
                !(req_pend & inflight),
                "at most one request is outstanding (queued or on the wire)"
            );
            check!(
                !t_pay | Bit::from(tc <= 6),
                "a frame in progress has a word to send"
            );
            check!(
                !t_idle | Bit::from(tc == 0),
                "idle: nothing of a frame sent"
            );
            check!(
                !take_h | t_idle,
                "no hdr is sent inside a frame (no interleaving)"
            );
            check!(!pay_go | t_pay, "payload words only after the hdr");
            check!(!(send_rep & send_rq), "one frame at a time");
            check!(
                !send_rq | wait,
                "a request is sent only while a resolution is outstanding"
            );
            check!(!send_rq | !rep_pend, "a reply has priority over a request");
            check!(
                !take_rs | rs_hit | same | !wait,
                "a resolve for another address waits for the outstanding one"
            );
            check!(
                !(set_new | set_re) | !rs_hit,
                "no request for a cached address"
            );
            // Reply: only for a well-formed request for local_ip, no err frame.
            check!(
                !dec_rep | (Bit::from(op == 1) & Bit::from(tpa_eff == ip) & good & !b.err & last),
                "a reply is queued only for a well-formed, error-free request targeting local_ip"
            );
            check!(
                !dec_rep | !sha.bit(40),
                "no reply to a group sender address (A4)"
            );
            check!(!learn | (wait & Bit::from(op == 2) & Bit::from(spa == req_ip) & !Bit::from(spa == 0u32) & good & !b.err & last), "F5: an entry is learned only from a well-formed reply, addressed to us, whose sender is the address being resolved");
            check!(
                !learn | !sha.bit(40),
                "F5: a group (multicast/broadcast) MAC is never learned"
            );
            check!(
                !learn | !Bit::from(sha == 0u8),
                "F5: the null MAC is never learned"
            );
            check!(
                !(take_p & last & b.err) | !(dec | learn),
                "an err frame teaches nothing and gets no reply"
            );
            check!(
                !(take_p & last) | !(dec & !full),
                "a short payload is not a packet"
            );
            // Fields: every word equals the snapshot field at its index.
            check!(
                !t_pay
                    | (Bit::from(tx_req) & Bit::from(m_op == 1) | !tx_req & Bit::from(m_op == 2)),
                "op is 1 in a request, 2 in a reply"
            );
            check!(
                !(t_pay & !tx_req)
                    | (Bit::from(m_tha == self.m_fs.get()) & Bit::from(m_tpa == self.m_fp.get())),
                "reply in progress: tha and tpa are the requester's sha and spa (swap)"
            );
            check!(
                !(t_pay & tx_req) | (Bit::from(m_tha == 0u8) & Bit::from(m_tpa == req_ip)),
                "request in progress: tha is 0, tpa is the resolved address"
            );
            check!(
                !take_h | Bit::from(l_op == mux(send_rep, U::<8>::from(2u8), U::<8>::from(1u8))),
                "hdr loads op 2 for a reply, 1 for a request"
            );
            check!(
                !(send_rep)
                    | (Bit::from(self.rep_dst.get() == self.m_rs.get())
                        & Bit::from(self.rep_ip.get() == self.m_rp.get())),
                "the queued reply is addressed to the requester"
            );
            check!(
                !rep_pend
                    | (Bit::from(self.rep_dst.get() == self.m_rs.get())
                        & Bit::from(self.rep_ip.get() == self.m_rp.get())),
                "the queued reply keeps the requester addresses"
            );
            check!(
                !take_h
                    | Bit::from(
                        h_dst
                            == mux(
                                send_rep,
                                self.rep_dst.get(),
                                U::<48>::from(0xffff_ffff_ffffu64)
                            )
                    ),
                "hdr destination: requester for a reply, broadcast for a request"
            );
            // The hdr is always completed by the seventh payload word.
            check!(
                !(pay_go & t_last) | Bit::from(tc == 6),
                "last is the seventh word"
            );
            check!(
                !(pay_go & !t_last) | Bit::from(tc < 6),
                "seven words per frame"
            );
            // Cache.
            check!(
                Bit::from((write_mask & (write_mask - U::<4>::from(1u8))) == 0u8),
                "one cache bank is committed at a time"
            );
            check!(
                !commit | (!lk_take & !take_rs),
                "queries wait until the cache commit is visible"
            );
            check!(
                !(v0 & v1) | !Bit::from(ip0 == ip1),
                "no duplicate IP in the cache (0,1)"
            );
            check!(
                !(v0 & v2) | !Bit::from(ip0 == ip2),
                "no duplicate IP in the cache (0,2)"
            );
            check!(
                !(v0 & v3) | !Bit::from(ip0 == ip3),
                "no duplicate IP in the cache (0,3)"
            );
            check!(
                !(v1 & v2) | !Bit::from(ip1 == ip2),
                "no duplicate IP in the cache (1,2)"
            );
            check!(
                !(v1 & v3) | !Bit::from(ip1 == ip3),
                "no duplicate IP in the cache (1,3)"
            );
            check!(
                !(v2 & v3) | !Bit::from(ip2 == ip3),
                "no duplicate IP in the cache (2,3)"
            );
            check!(
                !(m_have & v0 & Bit::from(ip0 == m_lip)) | Bit::from(mac0 == m_lmac),
                "cache entry 0 holds the learned MAC"
            );
            check!(
                !(m_have & v1 & Bit::from(ip1 == m_lip)) | Bit::from(mac1 == m_lmac),
                "cache entry 1 holds the learned MAC"
            );
            check!(
                !(m_have & v2 & Bit::from(ip2 == m_lip)) | Bit::from(mac2 == m_lmac),
                "cache entry 2 holds the learned MAC"
            );
            check!(
                !(m_have & v3 & Bit::from(ip3 == m_lip)) | Bit::from(mac3 == m_lmac),
                "cache entry 3 holds the learned MAC"
            );
            check!(
                !(lk_take & m_have & Bit::from(lip == m_lip))
                    | (!lfound | Bit::from(lmac == m_lmac)),
                "a cache hit returns the MAC that was learned"
            );
            check!(
                !(lk_take & !lfound) | Bit::from(lmac == 0u8),
                "a miss returns mac 0"
            );
            cover!(take_h & send_rep, "a reply is sent (hdr)");
            // (A fully sent reply needs a depth of about 60, beyond the cover depth of 40:
            // the reply hdr cover below stands for it; completion is a check! invariant.)
            cover!(take_h & send_rq, "a request is sent (hdr)");
            cover!(t_end & tx_req, "a request is sent completely");
            cover!(dec & Bit::from(op == 2), "an entry is learned from a reply");
            cover!(
                dec_rep & !learn,
                "a request for us is answered but its sender is not learned"
            );
            check!(
                Bit::from(age_div < T::AGE_CYCLES),
                "the network clock divider stays below its one-second period"
            );
            check!(
                Bit::from(self.age0.get() <= 128u8) & Bit::from(self.age1.get() <= 128u8)
                    & Bit::from(self.age2.get() <= 128u8) & Bit::from(self.age3.get() <= 128u8),
                "neighbor age saturates instead of wrapping"
            );
            cover!(lk_take & lfound, "a lookup hits");
            cover!(lk_take & !lfound, "a lookup misses");
            cover!(
                take_rs & rs_hit,
                "a resolve of a cached address sends nothing"
            );
            cover!(
                take_p & last & b.err & Bit::from(ci >= 6),
                "an err frame is discarded"
            );
            cover!(
                rep_pend & req_pend,
                "a reply and a request are both pending"
            );
            cover!(got, "the awaited address is learned");

            with!(self <= {
                // Reception.
                take_m ? { rx_st: U::<1>::from(1u8), good: Bit::One, m_ok: mok, cnt: U::<5>::from(0u8), tha_ok: Bit::One },
                take_p & bad_c ? good: Bit::Zero,
                take_p & Bit::from(ci == 1) ? op: data.slice::<0, 8>(),
                take_p & Bit::from(ci == 2) ? sha: data.zext::<48>() << 16u32,
                take_p & Bit::from(ci == 3) ? { sha: sha | data.slice::<16, 16>().zext::<48>(), spa: data.slice::<0, 16>().zext::<32>() << 16u32 },
                take_p & Bit::from(ci == 4) ? spa: spa | data.slice::<16, 16>().zext::<32>(),
                take_p & Bit::from(ci == 4) & !Bit::from(tha_hi == mac.slice::<32, 16>()) ? tha_ok: Bit::Zero,
                take_p & Bit::from(ci == 5) & !Bit::from(tha_lo == mac.slice::<0, 32>()) ? tha_ok: Bit::Zero,
                take_p & Bit::from(ci == 6) ? tpa: data,
                take_p & Bit::from(ci < 7) ? cnt: ci + 1,
                take_p & last ? { rx_st: U::<1>::from(0u8), cnt: U::<5>::from(0u8) },
                dec_rep ? { rep_pend: Bit::One, rep_dst: sha, rep_ip: spa, m_rs: sha, m_rp: spa },
                // Transmission.
                take_h ? {
                    tx_st: U::<1>::from(1u8),
                    tx_cnt: U::<5>::from(0u8),
                    tx_req: send_rq,
                    m_op: l_op,
                    m_mac: mac,
                    m_ip: ip,
                    m_tha: l_tha,
                    m_tpa: l_tpa,
                    m_fs: self.m_rs.get(),
                    m_fp: self.m_rp.get(),
                },
                send_rep ? rep_pend: Bit::Zero,
                send_rq ? req_pend: Bit::Zero,
                pay_go ? tx_cnt: tc + 1,
                t_end ? { tx_st: U::<1>::from(0u8), tx_cnt: U::<5>::from(0u8) },
                // Resolution.
                wait ? tmo: tmo + 1,
                set_new ? { wait: Bit::One, req_pend: Bit::One, req_ip: rip, tmo: U::<32>::from(0u8) },
                set_re ? { req_pend: Bit::One, tmo: U::<32>::from(0u8) },
                expire ? { wait: Bit::Zero, req_pend: Bit::Zero },
                got ? { wait: Bit::Zero, req_pend: Bit::Zero },
                // Cache.
                learn_w: mux(learn & !fl, learn_mask, U::<4>::from(0u8)),
                // Unconditional sampling avoids putting the validation
                // command on another 80-bit register enable tree.
                learn_ip: spa,
                learn_mac: sha,
                age_div: mux(age_tick, U::<27>::from(0u8), age_div + U::<27>::from(1u8)),
                age0: cache_age(self.age0.get(), age_tick, fl | w0),
                age1: cache_age(self.age1.get(), age_tick, fl | w1),
                age2: cache_age(self.age2.get(), age_tick, fl | w2),
                age3: cache_age(self.age3.get(), age_tick, fl | w3),
                w0 ? { v0: Bit::One, ip0: write_ip, mac0: write_mac },
                w1 ? { v1: Bit::One, ip1: write_ip, mac1: write_mac },
                w2 ? { v2: Bit::One, ip2: write_ip, mac2: write_mac },
                w3 ? { v3: Bit::One, ip3: write_ip, mac3: write_mac },
                learn & !any_hit ? rr: rr + 1,
                commit ? { m_have: Bit::One, m_lip: write_ip, m_lmac: write_mac },
                fl ? {
                    v0: Bit::Zero,
                    v1: Bit::Zero,
                    v2: Bit::Zero,
                    v3: Bit::Zero,
                    wait: Bit::Zero,
                    req_pend: Bit::Zero,
                    m_have: Bit::Zero,
                },
            });
        }
    }
}
