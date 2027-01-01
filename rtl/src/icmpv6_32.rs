// SPDX-License-Identifier: Apache-2.0
//! Native ICMPv6 echo and Neighbor Discovery, using aligned four-byte beats.
//! RFC 4861 §§7.2.3 and 7.2.5. Only a pending resolution may create a
//! mapping. Separate updates affect existing mappings only.
//! An advertisement with S clear creates a provisional (STALE) entry.
use super::arp::{ArpTiming, Board};
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::csum::{csum_fold, csum_ok, pseudo_v6};
use super::csum32::word_sum;
use super::icmpv6::NdLearn;
use super::ipv6_rx::Ip6Meta;
use super::ipv6_tx::Ip6TxReq;
use super::stream32::FrameWord32;
use std::marker::PhantomData;
use txhdl::comp::DefaultClock as SysClock;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

const IDLE: u8 = 0;
const ECHO: u8 = 1;
const DROP: u8 = 2;
const NDP: u8 = 3;
const CK0: u8 = 4;
const CK1: u8 = 5;
const CK2: u8 = 6;
const CK3: u8 = 7;
const REQ: u8 = 8;
const SEND: u8 = 9;
const RS0: u8 = 10;
const RS1: u8 = 11;

pub type Icmpv6Word32 = Icmpv6Word32With<Board>;

#[derive(Trace, Default)]
pub struct Icmpv6Word32With<T: ArpTiming> {
    pub st: Reg<U<4>>,
    pub pos: Reg<U<16>>,
    pub sum: Reg<U<32>>,
    pub src: Reg<U<128>>,
    pub dst: Reg<U<128>>,
    pub esrc: Reg<U<48>>,
    pub target: Reg<U<128>>,
    pub mac: Reg<U<48>>,
    pub remaining: Reg<U<9>>,
    pub option_mac: Reg<Bit>,
    pub option_seen: Reg<Bit>,
    pub option_bad: Reg<Bit>,
    pub bad: Reg<Bit>,
    pub good: Reg<Bit>,
    pub is_na: Reg<Bit>,
    pub na_s: Reg<Bit>,
    pub na_router: Reg<Bit>,
    pub na_override: Reg<Bit>,
    pub solicitation: Reg<Bit>,
    pub flag_s: Reg<Bit>,
    pub checksum: Reg<U<16>>,
    pub output_word: Reg<U<3>>,
    pub own: Reg<Bit>,
    pub to_target: Reg<Bit>,
    pub target_group: Reg<Bit>,
    pub unspecified: Reg<Bit>,
    pub non_multicast: Reg<Bit>,
    pub solicited: Reg<Bit>,
    pub source_target: Reg<Bit>,
    // One NS at a time. Even an early NA must drain the old SFD toggle
    // before another target can take ownership of the confirmation.
    #[async_reg]
    pub sfd1: Reg<Bit>,
    #[async_reg]
    pub sfd2: Reg<Bit>,
    pub sfd_seen: Reg<Bit>,
    pub in_flight: Reg<Bit>,
    // A unicast probe has its own SFD owner. The cache times retries
    // per address. The guard covers changes of mode, even after an
    // early NA or replacement of the entry before its SFD.
    pub nud_tx: Reg<Bit>,
    pub nud_flight: Reg<Bit>,
    pub nud_guard: Reg<U<27>>,
    pub nud_last: Reg<Bit>,
    pub nud_turn: Reg<Bit>,
    /// Confirmed NS departures for the current target (RFC 4861 §7.2.2).
    /// A blocked output never consumes an attempt or a response interval.
    pub attempts: Reg<U<2>>,
    pub waiting: Reg<Bit>,
    pub resolving: Reg<U<128>>,
    pub timeout: Reg<U<32>>,
    // The PHY is polled on SYS. The network side does not use a tentative
    // address until the last DAD probe has actually left and timed out.
    #[async_reg]
    pub dad_link1: Reg<Bit>,
    #[async_reg]
    pub dad_link2: Reg<Bit>,
    pub dad_ll_ready: Reg<Bit>,
    pub dad_gua_ready: Reg<Bit>,
    pub dad_ll_conflict: Reg<Bit>,
    pub dad_gua_conflict: Reg<Bit>,
    pub dad_tx: Reg<Bit>,
    pub dad_waiting: Reg<Bit>,
    pub dad_discard: Reg<Bit>,
    pub dad_count: Reg<U<8>>,
    _timing: PhantomData<T>,
}

#[lower]
impl<T: ArpTiming>
    Unit<
        (
            Rx<Ip6Meta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            Rx<U<128>>,
            In<Bit, SysClock>,
            In<Bit, SysClock>,
            In<U<8>>,
            In<Bit>, In<U<128>>, In<U<48>>,
        ),
        (Tx<Ip6TxReq>, Tx<FrameWord32>, Tx<NdLearn>, Out<U<39>>, Out<U<128>>, Out<U<2>>, Out<Bit>, Out<U<2>>, Out<U<3>>),
    > for Icmpv6Word32With<T>
{
    async fn run(
        &mut self,
        (meta, payload, local_ll, local_gua, gua_valid, local_mac, resolve, nd_sfd, phy_online, dad_transmits, nud_valid, nud_ip, nud_mac): (
            Rx<Ip6Meta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            Rx<U<128>>,
            In<Bit, SysClock>,
            In<Bit, SysClock>,
            In<U<8>>,
            In<Bit>, In<U<128>>, In<U<48>>,
        ),
        (req, out, learn, error_beat, error_dst, nd_result, nd_flight, dad_status, nud_status): (Tx<Ip6TxReq>, Tx<FrameWord32>, Tx<NdLearn>, Out<U<39>>, Out<U<128>>, Out<U<2>>, Out<Bit>, Out<U<2>>, Out<U<3>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let st = self.st.get();
            let first = Bit::from(st == IDLE);
            let echo = Bit::from(st == ECHO);
            let ndp = Bit::from(st == NDP);
            let ck0 = Bit::from(st == CK0);
            let ck1 = Bit::from(st == CK1);
            let ck2 = Bit::from(st == CK2);
            let ck3 = Bit::from(st == CK3);
            let rs0 = Bit::from(st == RS0);
            let rs1 = Bit::from(st == RS1);
            let generating = Bit::from(st == REQ);
            let sending = Bit::from(st == SEND);
            let m = meta.head();
            let w = payload.head();
            let typ = w.data.slice::<24, 8>();
            let code = w.data.slice::<16, 8>();
            let whole = Bit::from(w.keep == 15u8);
            let header_ok = Bit::from(code == 0u8) & whole & !w.last;
            let echo_ok =
                header_ok & Bit::from(typ == 128u8) & Bit::from(m.len >= 8u8) & !m.multicast
                & Bit::from(m.src > 1u128);
            let ndp_ok = header_ok
                & (Bit::from(typ == 135u8) | Bit::from(typ == 136u8))
                & Bit::from(m.len >= 24u8)
                & Bit::from(m.hop == 255u8);
            let resolve_have = Bit::from(resolve.peek().is_some());
            // A single owner serializes resolutions. A queued command must
            // never suppress the incoming advertisement for the current one.
            let waiting = self.waiting.get();
            let attempts = self.attempts.get();
            let in_flight = self.in_flight.get();
            let sfd_edge = self.sfd2.get() ^ self.sfd_seen.get();
            let nd_launch = waiting & in_flight & sfd_edge;
            let armed = waiting & !in_flight;
            let due = armed & Bit::from(self.timeout.get() == T::ND_TIMEOUT - 1);
            // The one interface probes LL first, then the optional GUA.
            // Neither DAD nor a resolution can steal the other's SFD toggle.
            let dad_enabled = Bit::from(dad_transmits.get() != 0u8);
            let online = self.dad_link2.get();
            let dad_tx = self.dad_tx.get();
            let dad_waiting = self.dad_waiting.get();
            let dad_armed = dad_waiting & !in_flight;
            let dad_due = dad_armed & Bit::from(self.timeout.get() == T::ND_TIMEOUT - 1);
            let ll_ready = !dad_enabled | (online & self.dad_ll_ready.get());
            let gua_ready = gua_valid.get() & (!dad_enabled | (online & self.dad_gua_ready.get()));
            dad_status.set(gua_ready.zext::<1>().concat::<1, 2>(ll_ready.zext::<1>()));
            let ll_pending = !ll_ready & !self.dad_ll_conflict.get();
            let gua_pending = gua_valid.get() & !gua_ready & !self.dad_gua_conflict.get();
            let probing = dad_enabled & online & (ll_pending | (ll_ready & gua_pending));
            // An ICMP message already at the receiver must be checked before
            // the deadline can release the address.
            let idle_rx = first & !Bit::from(meta.peek().is_some());
            let nud_tx = self.nud_tx.get();
            let nud_flight = self.nud_flight.get();
            let nud_sent = nud_flight & sfd_edge;
            let dad_start = idle_rx & probing & !dad_waiting & !waiting & !in_flight & !nud_flight;
            let dad_finish = idle_rx & dad_due;
            let dad_accept = dad_finish & probing & !self.dad_discard.get();
            let dad_last = Bit::from(self.dad_count.get() + 1u8 == dad_transmits.get());
            let dad_assign = dad_accept & dad_last;
            let retry = first & due & Bit::from(attempts != 3u8);
            // Alternate at transaction boundaries when both sources wait.
            // Guard both sides of each probe, including eviction and
            // reinsertion while its predecessor is still in TX. Consecutive
            // multicast resolutions keep the existing per-next-hop guard.
            let guarded = Bit::from(self.nud_guard.get() != 0u8);
            let slot = first & !waiting & !in_flight & !nud_flight
                & ll_ready & !probing & !dad_waiting;
            let nud_wants = !dad_enabled & nud_valid.get()
                & (!resolve_have | self.nud_turn.get());
            let resolve_take = slot & resolve_have & !nud_wants & !(guarded & self.nud_last.get());
            let nud_start = slot & nud_wants & !guarded;
            // Retire only between messages. A queue of back-to-back
            // messages must not hold an unanswered entry indefinitely.
            nud_status.set((first.zext::<3>() << 2u32)
                | (nud_sent.zext::<3>() << 1u32) | nud_start.zext::<3>());
            let start_ns = resolve_take | retry | dad_start | nud_start;
            let resolve_target = resolve.head();
            let _ = resolve.recv_if(resolve_take);
            let echo_first = first & echo_ok;
            let reply = echo_first | echo;
            let take = Bit::from(payload.peek().is_some())
                & (first | echo | ndp | Bit::from(st == DROP))
                & (!first | (Bit::from(meta.peek().is_some()) & !start_ns))
                & (!echo_first | req.ready())
                & (!reply | out.ready());
            let _ = payload.recv_if(take);
            let _ = meta.recv_if(take & first);
            let seed = pseudo_v6(m.src, m.dst, U::<8>::from(58u8), m.len.zext::<32>());
            let sum = mux(first, seed, self.sum.get()) + word_sum(w.data, w.keep);
            error_beat.set(super::ntp_icmp::tap(w.data, take, w.last,
                w.keep, !w.err & csum_ok(sum)));
            error_dst.set(mux(take & first, m.dst, U::<128>::from(0u8)));
            let old = w.data.slice::<0, 16>() ^ U::<16>::from(0xffffu16);
            let echo_ck =
                csum_fold(old.zext::<32>() + U::<32>::from(0x0100u32)) ^ U::<16>::from(0xffffu16);
            let pos = self.pos.get();
            let in_target = Bit::from(pos >= 8u8) & Bit::from(pos < 24u8);
            let remaining = self.remaining.get();
            let option_header = ndp & Bit::from(pos >= 24u8) & Bit::from(remaining == 0u8);
            let option_body = ndp & Bit::from(remaining != 0u8);
            let opt_type = w.data.slice::<24, 8>();
            let opt_len = w.data.slice::<16, 8>();
            let wanted = mux(self.is_na.get(), U::<8>::from(2u8), U::<8>::from(1u8));
            let mac_header = option_header & Bit::from(opt_type == wanted);
            let last_option = option_body & Bit::from(remaining == 1u8);
            let clean = Bit::from(pos == 20u8) | last_option;
            let bad = self.bad.get()
                | !whole
                | (option_header & Bit::from(opt_len == 0u8))
                | (w.last & !clean);
            let ndp_end = take & ndp & w.last;

            let target = self.target.get();
            let src = self.src.get();
            let dst = self.dst.get();
            let mac = self.mac.get();
            let own_now = Bit::from(target == local_ll.get())
                | (gua_valid.get() & Bit::from(target == local_gua.get()));
            let target_group = U::<128>::from(0xff02_0000_0000_0000_0000_0001_ff00_0000u128)
                | (target & U::<128>::from(0x00ff_ffffu128));
            let to_target = Bit::from(dst == target);
            let dad_ok = !self.to_target.get() & !self.option_seen.get();
            let ns_ok = self.own.get()
                & self.non_multicast.get()
                & self.target_group.get()
                & mux(self.unspecified.get(), dad_ok, !self.option_bad.get());
            let unicast_dst = Bit::from(dst.slice::<120, 8>() != 0xffu8);
            let all_nodes = U::<128>::from(0xff02_0000_0000_0000_0000_0000_0000_0001u128);
            let na_dst = unicast_dst | (!self.na_s.get() & Bit::from(dst == all_nodes));
            let na_valid = self.non_multicast.get() & !self.unspecified.get()
                & !self.option_bad.get() & na_dst & self.source_target.get();
            let pending = self.solicited.get() & waiting;
            let na_ok = na_valid & pending & self.option_seen.get();
            let learn_go = ck1 & self.is_na.get() & na_ok & learn.ready();
            // If the final interval ends during reception, let the frame
            // being checked finish. An accepted NA at CK1 wins the race.
            let exhausted = due & Bit::from(attempts == 3u8) & first;
            let own_drop = rs1 & self.own.get() & !dad_tx;
            let failed = exhausted | (own_drop & !nud_tx);
            // The client must retain the next-hop guard even if a valid
            // advertisement arrives before the synchronized departure.
            nd_flight.set(in_flight);
            nd_result.set(failed.zext::<1>().concat::<1, 2>(learn_go.zext::<1>()));
            // RFC 4862 §5.4.3–4. This MII path has no local multicast
            // loopback. A same-MAC competing host must still be detected.
            // A valid all-nodes NA does not need a TLLA or an active lookup.
            let dad_ns = !self.is_na.get() & self.unspecified.get() & ns_ok;
            // The input filter has already admitted the destination. For a
            // multicast NA, S must be zero on either subscribed group.
            let dad_na = self.is_na.get() & !self.unspecified.get()
                & (unicast_dst | !self.na_s.get());
            let conflict = ck1 & dad_enabled & online & self.own.get() & (dad_ns | dad_na);
            let target_ll = Bit::from(target == local_ll.get());
            let ll_conflict = conflict & target_ll & !ll_ready;
            let gua_conflict = conflict & !target_ll & !gua_ready;
            let assigned = mux(target_ll, ll_ready, gua_ready);
            // The DAD-only server has no IPv6 upstreams. On client profiles
            // refresh even while resolving another neighbor. No refresh may
            // acknowledge that command or allocate a slot on a miss.
            let reply_due = !self.is_na.get() & ns_ok & assigned;
            let ns_update = reply_due & !self.unspecified.get() & self.option_seen.get();
            // A role recheck can run while the old host mapping is still
            // live. Without TLLA only that existing entry may be updated.
            let na_update = self.is_na.get() & na_valid & !na_ok;
            let refresh = !dad_enabled & (ns_update | na_update);
            let refresh_go = ck1 & refresh & learn.ready();
            let ck1_done = ck1 & (learn.ready() | !(refresh | (self.is_na.get() & na_ok)));
            let ns_reply = ck1_done & reply_due;
            let ndp_done = ck1_done & !reply_due;
            let rs_go = rs1 & !self.own.get();
            let dad_go = rs1 & dad_tx;
            let reply_mac = mux(
                self.unspecified.get(),
                U::<48>::from(0x333300000001u64),
                mux(self.option_seen.get(), mac, self.esrc.get()),
            );
            let gen_src = mux(
                Bit::from(target.slice::<118, 10>() == 0x3fau16) | !gua_valid.get(),
                local_ll.get(),
                local_gua.get(),
            );
            let gen_mac = U::<48>::from(0x3333ff000000u64) | target.slice::<0, 24>().zext::<48>();
            let sol = self.solicitation.get();
            let flag = mux(
                self.flag_s.get(),
                U::<16>::from(0x6000u16),
                U::<16>::from(0x2000u16),
            );
            let gen_len = mux(dad_tx, U::<16>::from(24u8), U::<16>::from(32u8));
            let len_k = mux(
                sol,
                mux(dad_tx, U::<32>::from(0x87000000u32), U::<32>::from(0x87000101u32)),
                ((U::<16>::from(0x8800u16) + flag).zext::<32>() << 16u32)
                    | U::<32>::from(0x0201u32),
            );
            let req_go = generating & req.ready();
            if ((take & echo_first) | req_go).to_bool() {
                req.send(Ip6TxReq {
                    dst_mac: mux(generating, self.esrc.get(), m.eth_src),
                    dst_ip: mux(generating, src, m.src),
                    src_ip: mux(generating, mux(sol, dst, target), m.dst),
                    next: U::<8>::from(58u8),
                    len: mux(generating, gen_len, m.len),
                    hop: mux(generating, U::<8>::from(255u8), U::<8>::from(64u8)),
                });
            }
            if (learn_go | refresh_go).to_bool() {
                learn.send(NdLearn {
                    ip: mux(self.is_na.get(), target, src),
                    mac,
                    stale: !self.is_na.get() | !self.na_s.get(),
                    router: self.is_na.get() & self.na_router.get(),
                    update: refresh_go,
                    from_ns: !self.is_na.get(),
                    override_mac: self.is_na.get() & self.na_override.get(),
                    has_mac: self.option_seen.get(),
                });
            }

            let oc = self.output_word.get();
            let type_word = mux(
                sol,
                U::<32>::from(0x87000000u32),
                U::<32>::from(0x88000000u32),
            ) | self.checksum.get().zext::<32>();
            let flags_word = mux(sol, U::<32>::from(0u8), flag.zext::<32>() << 16u32);
            let opt_word = mux(
                sol,
                U::<32>::from(0x01010000u32),
                U::<32>::from(0x02010000u32),
            ) | mac.slice::<32, 16>().zext::<32>();
            let gen_word = mux(
                oc == 0u8,
                type_word,
                mux(
                    oc == 1u8,
                    flags_word,
                    mux(
                        oc == 6u8,
                        opt_word,
                        mux(oc == 7u8, mac.slice::<0, 32>(), target.slice::<96, 32>()),
                    ),
                ),
            );
            let send = sending & out.ready();
            let send_end = send & mux(dad_tx, Bit::from(oc == 5u8), Bit::from(oc == 7u8));
            let ns_end = send_end & sol & !dad_tx & !nud_tx;
            let nud_end = send_end & sol & nud_tx;
            let dad_end = send_end & dad_tx;
            if ((take & reply) | send).to_bool() {
                out.send(FrameWord32 {
                    data: mux(
                        sending,
                        gen_word,
                        mux(
                            first,
                            U::<32>::from(0x81000000u32) | echo_ck.zext::<32>(),
                            w.data,
                        ),
                    ),
                    keep: mux(sending, U::<4>::from(15u8), w.keep),
                    last: mux(sending, send_end, w.last),
                    err: !sending & w.last & (w.err | !csum_ok(sum)),
                });
            }
            check!(
                !learn_go | (self.waiting.get() & Bit::from(target == self.resolving.get())),
                "only an outstanding resolution learns a neighbor"
            );
            check!(!(refresh_go & (learn_go | failed)), "a cache refresh never completes a resolution");
            check!(!ns_end | Bit::from(attempts < 3u8), "at most three NS per resolution");
            check!(!armed | Bit::from(attempts != 0u8), "only a confirmed NS starts a timer");
            check!(!(learn_go & failed), "an NA cannot succeed and fail together");
            cover!(exhausted, "the last NS timed out");
            cover!(learn_go & due, "NA accepted at the deadline");
            check!(!rs_go | !self.own.get(), "never resolve a local address");
            check!(!(nud_flight & in_flight), "one owner per NS departure");
            check!(!nud_tx | !(waiting | dad_tx | dad_waiting), "a probe cannot own a resolution");
            check!(!(waiting & dad_waiting), "one owner per NS confirmation");
            check!(!dad_assign | (!in_flight & online & dad_due), "DAD requires a full interval after SFD");
            check!(!dad_enabled | !gua_ready | ll_ready, "global address requires link-local DAD");
            check!(!ns_reply | assigned, "DAD never replies to the tentative target");
            cover!(dad_assign & ll_ready, "DAD completes both local addresses");
            cover!(ll_conflict, "duplicate link-local address");

            check!(!learn_go | (self.is_na.get() & self.solicited.get() & self.source_target.get()), "NDP learning requires an advertisement from the queried target");
            check!(!learn_go | (self.option_seen.get() & !self.option_bad.get() & na_dst), "NDP learning requires a valid link-layer option and destination");
            check!(!ns_reply | (self.own.get() & self.non_multicast.get() & self.target_group.get()), "NDP only answers solicitations for a local unicast target");
            check!(!(ns_reply & self.unspecified.get()) | dad_ok, "DAD solicitation has no source-link-layer option and is multicast");
            cover!(learn_go & self.na_s.get(), "a solicited neighbor advertisement is learned");
            cover!(learn_go & !self.na_s.get(), "a provisional neighbor is learned during resolution");
            cover!(ns_reply, "a local neighbor solicitation is answered");
            cover!(rs_go, "resolution emits a neighbor solicitation");
            cover!(ndp_end & (bad | !csum_ok(sum)), "invalid NDP is rejected");
            with!(self <= {
                own: own_now, to_target: to_target,
                target_group: to_target | Bit::from(dst == target_group),
                unspecified: Bit::from(src == 0u8), non_multicast: Bit::from(target.slice::<120, 8>() != 0xffu8),
                solicited: self.waiting.get() & Bit::from(target == self.resolving.get()),
                source_target: Bit::from(src == target),
                sfd1: nd_sfd.get(), sfd2: self.sfd1.get(), sfd_seen: self.sfd2.get(),
                dad_link1: phy_online.get(), dad_link2: self.dad_link1.get(),
                sfd_edge ? { in_flight: Bit::Zero, nud_flight: Bit::Zero },
                guarded ? nud_guard: self.nud_guard.get() - 1u8,
                sfd_edge & (nud_flight | (in_flight & !dad_waiting)) ? {
                    nud_guard: U::<27>::from(T::ND_TIMEOUT - 1), nud_last: nud_flight,
                },
                resolve_take ? nud_turn: Bit::One,
                nud_start ? { nud_tx: Bit::One, esrc: nud_mac.get(), nud_turn: Bit::Zero },
                nud_end ? { nud_tx: Bit::Zero, nud_flight: Bit::One },
                own_drop ? nud_tx: Bit::Zero,
                (armed & !due) | (dad_armed & !dad_due) ? timeout: self.timeout.get() + 1u8,
                dad_start ? dad_tx: Bit::One,
                dad_end ? {
                    dad_tx: Bit::Zero, dad_waiting: Bit::One, in_flight: Bit::One,
                    timeout: U::<32>::from(0u8),
                },
                // A link interruption invalidates the probe. Drain its SFD
                // and interval before starting again, even on a quick return.
                !online & (dad_tx | dad_waiting) ? dad_discard: Bit::One,
                dad_finish ? { dad_waiting: Bit::Zero, dad_discard: Bit::Zero },
                dad_accept & !dad_last ? dad_count: self.dad_count.get() + 1u8,
                dad_assign | !online ? dad_count: U::<8>::from(0u8),
                dad_assign & !ll_ready ? dad_ll_ready: Bit::One,
                dad_assign & ll_ready ? dad_gua_ready: Bit::One,
                !online ? { dad_ll_ready: Bit::Zero, dad_gua_ready: Bit::Zero },
                ll_conflict ? dad_ll_conflict: Bit::One,
                gua_conflict ? dad_gua_conflict: Bit::One,
                start_ns ? {
                    target: mux(dad_start, mux(ll_ready, local_gua.get(), local_ll.get()),
                        mux(nud_start, nud_ip.get(), mux(retry, self.resolving.get(), resolve_target))),
                    st: U::<4>::from(RS0),
                    waiting: Bit::Zero,
                },
                ns_end ? {
                    waiting: Bit::One, in_flight: Bit::One, timeout: U::<32>::from(0u8),
                },
                nd_launch ? {
                    attempts: attempts + 1u8, timeout: U::<32>::from(0u8),
                },
                learn_go | failed ? {
                    waiting: Bit::Zero, attempts: U::<2>::from(0u8), timeout: U::<32>::from(0u8),
                },
                rs0 ? st: U::<4>::from(RS1),
                own_drop ? st: U::<4>::from(IDLE),
                rs_go | dad_go ? { st: U::<4>::from(CK2), solicitation: Bit::One, flag_s: Bit::Zero,
                    dst: mux(dad_tx, U::<128>::from(0u8), gen_src), src: mux(nud_tx, target, target_group),
                    esrc: mux(nud_tx, self.esrc.get(), gen_mac), mac: mux(dad_tx, U::<48>::from(0u8), local_mac.get()) },
                rs_go & !nud_tx ? resolving: target,
                take ? { sum: sum, pos: pos + 4u8 },
                take & first ? { src: m.src, dst: m.dst, esrc: m.eth_src, is_na: Bit::from(typ == 136u8),
                    option_seen: Bit::Zero, option_bad: Bit::Zero, option_mac: Bit::Zero, bad: Bit::Zero,
                    remaining: U::<9>::from(0u8),
                    st: mux(echo_ok, U::<4>::from(ECHO), mux(ndp_ok, U::<4>::from(NDP), U::<4>::from(DROP))) },
                take & ndp & Bit::from(pos == 4u8) ? { na_s: w.data.bit(30), na_router: w.data.bit(31), na_override: w.data.bit(29) },
                take & ndp & in_target ? target: (target << 32u32) | w.data.zext::<128>(),
                take & option_header ? { remaining: (opt_len.zext::<9>() << 1u32) - 1u8,
                    option_mac: mac_header, option_seen: self.option_seen.get() | mac_header,
                    option_bad: self.option_bad.get() | (mac_header & (self.option_seen.get() | Bit::from(opt_len != 1u8))) },
                take & mac_header ? mac: w.data.slice::<0, 16>().zext::<48>() << 32u32,
                take & option_body ? remaining: remaining - 1u8,
                take & option_body & self.option_mac.get() & last_option ? mac: mac | w.data.zext::<48>(),
                take & ndp ? bad: bad,
                ndp_end ? { st: U::<4>::from(CK0), good: !bad & !w.err & csum_ok(sum), pos: U::<16>::from(0u8) },
                take & w.last & !ndp ? { st: U::<4>::from(IDLE), pos: U::<16>::from(0u8) },
                ck0 ? st: mux(self.good.get(), U::<4>::from(CK1), U::<4>::from(IDLE)),
                ndp_done ? st: U::<4>::from(IDLE),
                ns_reply ? { st: U::<4>::from(CK2), solicitation: Bit::Zero, flag_s: !self.unspecified.get(),
                    src: mux(self.unspecified.get(), all_nodes, src), esrc: reply_mac, mac: local_mac.get() },
                ck2 ? { sum: pseudo_v6(mux(sol, dst, target), src, U::<8>::from(58u8), gen_len.zext::<32>()), st: U::<4>::from(CK3) },
                ck3 ? { sum: self.sum.get() + pseudo_v6(target, mac.zext::<128>() << 80u32, U::<8>::from(0u8), len_k), st: U::<4>::from(REQ) },
                req_go ? { checksum: csum_fold(self.sum.get()) ^ U::<16>::from(0xffffu16), st: U::<4>::from(SEND), output_word: U::<3>::from(0u8) },
                send ? output_word: oc + 1u8,
                send & Bit::from(oc >= 2u8) & Bit::from(oc < 6u8) ? target: target << 32u32,
                send_end ? { st: U::<4>::from(IDLE), output_word: U::<3>::from(0u8), solicitation: Bit::Zero },
            });
        }
    }
}
