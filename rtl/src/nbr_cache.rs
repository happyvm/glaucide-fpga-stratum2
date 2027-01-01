// SPDX-License-Identifier: Apache-2.0
//! IPv6 neighbor cache (task T3.6), domain `DefaultClock`: 4 entries
//! (IPv6 address to MAC), the IPv6 counterpart of the cache of `arp.rs`.
//!
//! # Ports
//!
//! Inputs: `learn` (`Rx<NdLearn>`, from `icmpv6`), `lookup` (`Rx<U<128>>`,
//! the address the NTP client wants the MAC of), `flush` (`In<Bit>`, wire).
//! Output: `rsp` (`Tx<NdEntry>`, `super::icmpv6::NdEntry`).
//! Addresses are `U<128>` with the first wire byte in the most significant
//! byte, MACs as in `eth_rx`.
//!
//! # Behaviour
//!
//! * A pending resolution can allocate an entry. Other valid NAs update
//!   live entries only, subject to Override. NS with a changed SLLA updates
//!   an existing source and preserves its router role (RFC 4861 §7.2).
//!   Consume every event. Allocate at `rr` only when no slot has this IP.
//!   Renew an expired slot in place only on a new resolution.
//!   A lookup returns the pre-write MAC and router flag.
//!   A solicited NA confirms a mapping, even without TLLA. Replacing a
//!   MAC without confirmation marks it STALE. Unsolicited repetitions
//!   of the same MAC never prolong the mapping.
//! * `lookup(ip)`: taken when `rsp` has room; answered on `rsp` in the cycle it
//!   is taken (the channel adds one): `found = 1` and the entry's MAC on a hit,
//!   `found = 0` and `mac = 0` on a miss. Exactly one `rsp` per `lookup`, in
//!   order.
//! * Same-cycle `learn` and `lookup`: both are processed in that cycle; the
//!   lookup sees the cache **as it was before** the learn (registers), so a
//!   lookup concurrent with the learn of its own address still misses; the
//!   client polls, the next lookup hits. There is no priority to arbitrate:
//!   they use separate ports.
//! * `flush` (wire, level): in a cycle where it is high all entries become
//!   invalid and `rr` is cleared; it has priority over a `learn` of the same
//!   cycle (that learn is lost); a lookup of that cycle still sees the old
//!   contents.
//! * A solicited NA starts REACHABLE. After 16..45 one-second ticks
//!   the next use of the mapping triggers DELAY (5 s), then PROBE.
//!   The sole client reports use on UDP admission. Cache reads, including
//!   refused routes, do not count. Unused mappings expire at tick 128.
//! * One NS can be in flight. The ICMPv6 producer returns acceptance,
//!   departure and RX idle in nud_status[0..2] after a registered channel.
//!   The cache owns the three-attempt budget and timer for each address.
use super::arp::{cache_age, ArpTiming, Board};
use std::marker::PhantomData;
use super::comp::{mux, Clock, DefaultClock, In, Out, Reg, Rx, Tx, Unit};
use super::icmpv6::{NdEntry, NdLearn};
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

pub type NbrCache = NbrCacheWith<Board>;

// Apply RFC 4861 §7.2.3 / §7.2.5 only to complete mappings. The four
// bits drive independent enables: MAC, router, STALE, REACHABLE.
// An unanswered conflict (O=0) cannot extend the mapping's lifetime.
#[lower]
fn refresh_action(active: Bit, changed: Bit, stale: Bit, from_ns: Bit,
                  replace: Bit, provisional: Bit) -> U<4> {
    let accepted = active & !from_ns & (!changed | replace);
    let write = active & changed & (from_ns | replace);
    let mark = (write & (from_ns | provisional))
        | (active & changed & !from_ns & !replace & !stale);
    let confirm = accepted & !provisional;
    write.zext::<4>() | (accepted.zext::<4>() << 1u32)
        | (mark.zext::<4>() << 2u32) | (confirm.zext::<4>() << 3u32)
}

// The client, ICMP and cache run in the same network domain. Register
// the four return bits together, keeping the 176-bit probe path forward
// only. The receiver drains one sample on every cycle, including on flush.
#[derive(Trace, Default)]
pub struct NudFeedback {}

#[lower]
impl Unit<(In<Bit>, In<U<3>>), Tx<U<4>>> for NudFeedback {
    async fn run(&mut self, (used, status): (In<Bit>, In<U<3>>), tx: Tx<U<4>>) {
        loop {
            DefaultClock::rising().await;
            check!(tx.ready(), "NUD events are never backpressured");
            if tx.ready().to_bool() {
                tx.send(used.get().zext::<1>().concat::<3, 4>(status.get()));
            }
        }
    }
}

#[derive(Trace, Default)]
pub struct NudEvents {}

#[lower]
impl Unit<Rx<U<4>>, (Out<Bit>, Out<U<3>>)> for NudEvents {
    async fn run(&mut self, rx: Rx<U<4>>, (used, status): (Out<Bit>, Out<U<3>>)) {
        loop {
            DefaultClock::rising().await;
            let valid = Bit::from(rx.peek().is_some());
            let data = mux(valid, rx.head(), U::<4>::from(0u8));
            let _ = rx.recv_if(valid);
            used.set(data.bit(3));
            status.set(data.slice::<0, 3>());
        }
    }
}

// One-hot rotation from the successor of the last accepted slot.
#[lower]
fn probe_slot(due: U<4>, cursor: U<2>) -> U<4> {
    let mask = mux(cursor.bit(1), mux(cursor.bit(0), U::<4>::from(8u8), U::<4>::from(12u8)),
        mux(cursor.bit(0), U::<4>::from(14u8), U::<4>::from(15u8)));
    let suffix = due & mask;
    let eligible = mux(Bit::from(suffix == 0u8), due, suffix);
    eligible & (U::<4>::from(0u8) - eligible)
}

#[derive(Trace, Default)]
pub struct NbrCacheWith<T: ArpTiming> {
    _timing: PhantomData<T>,
    // Independent of the disciplined clock. An NTP step cannot make a
    // stale mapping young again. The divider phase survives a cache flush.
    pub age_div: Reg<U<27>>,
    // Sample a free-running five-bit LFSR at confirmation. One tick
    // of divider uncertainty gives a wall-clock range of 15..45 s.
    pub reach_rng: Reg<U<5>>,
    pub nud_selected: Reg<U<4>>,
    pub nud_offer: Reg<U<4>>,
    pub nud_pending: Reg<U<4>>,
    pub nud_active: Reg<U<4>>,
    pub nud_rr: Reg<U<2>>,
    pub reach0: Reg<U<6>>,
    pub nud_timer0: Reg<U<29>>,
    pub nud_count0: Reg<U<2>>,
    pub reach1: Reg<U<6>>,
    pub nud_timer1: Reg<U<29>>,
    pub nud_count1: Reg<U<2>>,
    pub reach2: Reg<U<6>>,
    pub nud_timer2: Reg<U<29>>,
    pub nud_count2: Reg<U<2>>,
    pub reach3: Reg<U<6>>,
    pub nud_timer3: Reg<U<29>>,
    pub nud_count3: Reg<U<2>>,
    pub age0: Reg<U<8>>,
    pub age1: Reg<U<8>>,
    pub age2: Reg<U<8>>,
    pub age3: Reg<U<8>>,
    pub v0: Reg<Bit>,
    pub v1: Reg<Bit>,
    pub v2: Reg<Bit>,
    pub v3: Reg<Bit>,
    pub ip0: Reg<U<128>>,
    pub ip1: Reg<U<128>>,
    pub ip2: Reg<U<128>>,
    pub ip3: Reg<U<128>>,
    pub mac0: Reg<U<48>>,
    pub mac1: Reg<U<48>>,
    pub mac2: Reg<U<48>>,
    pub mac3: Reg<U<48>>,
    pub stale0: Reg<Bit>,
    pub stale1: Reg<Bit>,
    pub stale2: Reg<Bit>,
    pub stale3: Reg<Bit>,
    pub router0: Reg<Bit>,
    pub router1: Reg<Bit>,
    pub router2: Reg<Bit>,
    pub router3: Reg<Bit>,
    pub rr: Reg<U<2>>,
    // Monitors (check!/cover! only): the last pair learned, and whether flush was high.
    pub m_have: Reg<Bit>,
    pub m_lip: Reg<U<128>>,
    pub m_lmac: Reg<U<48>>,
    pub m_fl: Reg<Bit>,
}

#[lower]
impl<T: ArpTiming> Unit<(Rx<NdLearn>, Rx<U<128>>, In<Bit>, In<Bit>, In<U<3>>), (Tx<NdEntry>, Out<Bit>, Out<U<128>>, Out<U<48>>)> for NbrCacheWith<T> {
    async fn run(
        &mut self,
        (learn, lookup, flush, nd_used, nud_status): (Rx<NdLearn>, Rx<U<128>>, In<Bit>, In<Bit>, In<U<3>>),
        (rsp, nud_valid, nud_ip, nud_mac): (Tx<NdEntry>, Out<Bit>, Out<U<128>>, Out<U<48>>),
    ) {
        loop {
            DefaultClock::rising().await;
            let fl = flush.get();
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

            // Learn: update in place, else replace at the round-robin pointer.
            let ln = Bit::from(learn.peek().is_some());
            let l = learn.head();
            let _ = learn.recv_if(ln);
            let lh0 = v0 & Bit::from(ip0 == l.ip);
            let lh1 = v1 & Bit::from(ip1 == l.ip);
            let lh2 = v2 & Bit::from(ip2 == l.ip);
            let lh3 = v3 & Bit::from(ip3 == l.ip);
            let any_hit = lh0 | lh1 | lh2 | lh3;
            let insert = ln & !l.update & !l.from_ns & l.has_mac;
            let valid = insert | (ln & l.update);
            let new0 = insert & ((lh0 & !fresh0) | (!any_hit & Bit::from(rr == 0u8)));
            let action0 = refresh_action(valid & lh0 & fresh0,
                l.has_mac & Bit::from(mac0 != l.mac), self.stale0.get(), l.from_ns, l.override_mac, l.stale);
            let w0 = new0 | action0.bit(0);
            let new1 = insert & ((lh1 & !fresh1) | (!any_hit & Bit::from(rr == 1u8)));
            let action1 = refresh_action(valid & lh1 & fresh1,
                l.has_mac & Bit::from(mac1 != l.mac), self.stale1.get(), l.from_ns, l.override_mac, l.stale);
            let w1 = new1 | action1.bit(0);
            let new2 = insert & ((lh2 & !fresh2) | (!any_hit & Bit::from(rr == 2u8)));
            let action2 = refresh_action(valid & lh2 & fresh2,
                l.has_mac & Bit::from(mac2 != l.mac), self.stale2.get(), l.from_ns, l.override_mac, l.stale);
            let w2 = new2 | action2.bit(0);
            let new3 = insert & ((lh3 & !fresh3) | (!any_hit & Bit::from(rr == 3u8)));
            let action3 = refresh_action(valid & lh3 & fresh3,
                l.has_mac & Bit::from(mac3 != l.mac), self.stale3.get(), l.from_ns, l.override_mac, l.stale);
            let w3 = new3 | action3.bit(0);

            // Lookup: answered from the registers of this cycle.
            let lk_v = Bit::from(lookup.peek().is_some());
            let lip = lookup.head();
            let lk_take = lk_v & rsp.ready();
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
                rsp.send(NdEntry {
                    router: (k0 & self.router0.get()) | (k1 & self.router1.get())
                        | (k2 & self.router2.get()) | (k3 & self.router3.get()),
                    found: lfound,
                    mac: lmac,
                });
            }

            // A lookup is not evidence of use. Keep the identity of the
            // mapping, invalidating it on replacement even in the same cycle.
            let used = nd_used.get();
            let status = nud_status.get();
            let ack = status.bit(0);
            let sent = status.bit(1);
            let idle = status.bit(2);
            let selected = self.nud_selected.get();
            let active = self.nud_active.get();
            let pending = self.nud_pending.get();
            let offer = self.nud_offer.get();
            let zero = U::<4>::from(0u8);
            let rng = self.reach_rng.get();
            let advance = (rng << 1u32) | (rng.bit(4) ^ rng.bit(2)).zext::<5>();
            let sample = mux(Bit::from(rng == 0u8) | Bit::from(rng == 31u8),
                U::<6>::from(30u8), rng.zext::<6>() + 15u8);

            // An in-flight NS may outlive its entry. Disown its SFD on any
            // replacement or confirmation. No other NS can take its place
            // until the producer has drained that physical departure.
            let expire0 = active.bit(0) & Bit::from(self.nud_count0.get() == 3u8)
                & Bit::from(self.nud_timer0.get() == 0u8) & idle & !(ln & lh0);
            let stop0 = fl | !fresh0 | w0 | action0.bit(3) | expire0;
            let use0 = used & selected.bit(0) & self.stale0.get() & !active.bit(0) & !stop0;
            let due0 = active.bit(0) & !stop0 & Bit::from(self.nud_timer0.get() == 0u8)
                & Bit::from(self.nud_count0.get() != 3u8);
            let expire1 = active.bit(1) & Bit::from(self.nud_count1.get() == 3u8)
                & Bit::from(self.nud_timer1.get() == 0u8) & idle & !(ln & lh1);
            let stop1 = fl | !fresh1 | w1 | action1.bit(3) | expire1;
            let use1 = used & selected.bit(1) & self.stale1.get() & !active.bit(1) & !stop1;
            let due1 = active.bit(1) & !stop1 & Bit::from(self.nud_timer1.get() == 0u8)
                & Bit::from(self.nud_count1.get() != 3u8);
            let expire2 = active.bit(2) & Bit::from(self.nud_count2.get() == 3u8)
                & Bit::from(self.nud_timer2.get() == 0u8) & idle & !(ln & lh2);
            let stop2 = fl | !fresh2 | w2 | action2.bit(3) | expire2;
            let use2 = used & selected.bit(2) & self.stale2.get() & !active.bit(2) & !stop2;
            let due2 = active.bit(2) & !stop2 & Bit::from(self.nud_timer2.get() == 0u8)
                & Bit::from(self.nud_count2.get() != 3u8);
            let expire3 = active.bit(3) & Bit::from(self.nud_count3.get() == 3u8)
                & Bit::from(self.nud_timer3.get() == 0u8) & idle & !(ln & lh3);
            let stop3 = fl | !fresh3 | w3 | action3.bit(3) | expire3;
            let use3 = used & selected.bit(3) & self.stale3.get() & !active.bit(3) & !stop3;
            let due3 = active.bit(3) & !stop3 & Bit::from(self.nud_timer3.get() == 0u8)
                & Bit::from(self.nud_count3.get() != 3u8);
            let hit = (k0.zext::<4>() << 0u32) | (k1.zext::<4>() << 1u32) | (k2.zext::<4>() << 2u32) | (k3.zext::<4>() << 3u32);
            let start = (use0.zext::<4>() << 0u32) | (use1.zext::<4>() << 1u32) | (use2.zext::<4>() << 2u32) | (use3.zext::<4>() << 3u32);
            let stop = (stop0.zext::<4>() << 0u32) | (stop1.zext::<4>() << 1u32) | (stop2.zext::<4>() << 2u32) | (stop3.zext::<4>() << 3u32);
            let due = (due0.zext::<4>() << 0u32) | (due1.zext::<4>() << 1u32) | (due2.zext::<4>() << 2u32) | (due3.zext::<4>() << 3u32);
            let pick = mux(!ack & Bit::from(pending == 0u8), probe_slot(due, self.nud_rr.get()), zero);
            let accepted = mux(ack, offer, zero);
            let fired = mux(sent, pending, zero);
            let slot = (accepted.bit(1) | accepted.bit(3)).zext::<2>()
                | ((accepted.bit(2) | accepted.bit(3)).zext::<2>() << 1u32);
            nud_valid.set(Bit::from(pick != 0u8));
            nud_ip.set(mux(pick.bit(0), ip0, mux(pick.bit(1), ip1, mux(pick.bit(2), ip2, ip3))));
            nud_mac.set(mux(pick.bit(0), mac0, mux(pick.bit(1), mac1, mux(pick.bit(2), mac2, mac3))));

            // ---- formal properties (orchestrator; docs/formal.md, rows "ARP" and "ICMPv6 / NDP") ----
            let m_have = self.m_have.get();
            let m_lip = self.m_lip.get();
            let m_lmac = self.m_lmac.get();
            check!(
                !(v0 & v1) | !Bit::from(ip0 == ip1),
                "no duplicate address in the cache (0,1)"
            );
            check!(
                !(v0 & v2) | !Bit::from(ip0 == ip2),
                "no duplicate address in the cache (0,2)"
            );
            check!(
                !(v0 & v3) | !Bit::from(ip0 == ip3),
                "no duplicate address in the cache (0,3)"
            );
            check!(
                !(v1 & v2) | !Bit::from(ip1 == ip2),
                "no duplicate address in the cache (1,2)"
            );
            check!(
                !(v1 & v3) | !Bit::from(ip1 == ip3),
                "no duplicate address in the cache (1,3)"
            );
            check!(
                !(v2 & v3) | !Bit::from(ip2 == ip3),
                "no duplicate address in the cache (2,3)"
            );
            check!(
                !(m_have & v0 & Bit::from(ip0 == m_lip)) | Bit::from(mac0 == m_lmac),
                "entry 0 holds the learned MAC"
            );
            check!(
                !(m_have & v1 & Bit::from(ip1 == m_lip)) | Bit::from(mac1 == m_lmac),
                "entry 1 holds the learned MAC"
            );
            check!(
                !(m_have & v2 & Bit::from(ip2 == m_lip)) | Bit::from(mac2 == m_lmac),
                "entry 2 holds the learned MAC"
            );
            check!(
                !(m_have & v3 & Bit::from(ip3 == m_lip)) | Bit::from(mac3 == m_lmac),
                "entry 3 holds the learned MAC"
            );
            check!(
                !(lk_take & m_have & Bit::from(lip == m_lip))
                    | (!lfound | Bit::from(lmac == m_lmac)),
                "a hit returns the MAC that was learned"
            );
            check!(
                !(lk_take & !lfound) | Bit::from(lmac == 0u8),
                "a miss returns mac 0"
            );
            check!(
                !(lk_take & !(v0 | v1 | v2 | v3)) | !lfound,
                "an empty cache never hits"
            );
            check!(
                !self.m_fl.get() | !(v0 | v1 | v2 | v3),
                "after a flush every entry is invalid, even with a learn in the same cycle"
            );
            check!(
                !self.m_fl.get() | Bit::from(rr == 0u8),
                "after a flush the pointer is cleared"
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
            cover!((w0 | w1 | w2 | w3) & any_hit, "an address is updated in place");
            cover!(insert & !any_hit & fl, "a learn is lost to a flush");
            cover!(
                insert & !any_hit & Bit::from(rr == 3u8) & v0 & v1 & v2 & v3,
                "the fifth address evicts the first"
            );

            with!(self <= {
                age_div: mux(age_tick, U::<27>::from(0u8), age_div + U::<27>::from(1u8)),
                reach_rng: mux(Bit::from(rng == 0u8), U::<5>::from(1u8), advance),
                nud_selected: mux(lk_take, hit, mux(used, zero, selected)) & !stop,
                nud_offer: pick,
                nud_active: (active | start) & !stop,
                nud_pending: mux(sent, zero, pending | accepted) & !stop,
                ack & Bit::from(offer != 0u8) ? nud_rr: slot + 1u8,
                fl ? nud_rr: U::<2>::from(0u8),

                age0: cache_age(self.age0.get(), age_tick, fl | active.bit(0) | use0),
                age_tick & fresh0 & Bit::from(self.age0.get() + 1u8 == self.reach0.get().zext::<8>()) ? stale0: Bit::One,
                w0 | action0.bit(3) ? reach0: sample,
                Bit::from(self.nud_timer0.get() != 0u8) ? nud_timer0: self.nud_timer0.get() - 1u8,
                use0 ? nud_timer0: U::<29>::from(5 * T::AGE_CYCLES - 1),
                fired.bit(0) ? {
                    nud_count0: self.nud_count0.get() + 1u8,
                    nud_timer0: U::<29>::from(T::ND_TIMEOUT - 1),
                },
                stop0 ? { nud_count0: U::<2>::from(0u8), nud_timer0: U::<29>::from(0u8) },
                expire0 & !fl ? age0: U::<8>::from(128u8),
                w0 ? { v0: Bit::One, ip0: l.ip, mac0: l.mac },
                new0 | action0.bit(1) ? router0: l.router,
                new0 ? stale0: l.stale,
                action0.bit(2) ? stale0: Bit::One,
                action0.bit(3) ? stale0: Bit::Zero,
                w0 | action0.bit(3) ? age0: U::<8>::from(0u8),

                age1: cache_age(self.age1.get(), age_tick, fl | active.bit(1) | use1),
                age_tick & fresh1 & Bit::from(self.age1.get() + 1u8 == self.reach1.get().zext::<8>()) ? stale1: Bit::One,
                w1 | action1.bit(3) ? reach1: sample,
                Bit::from(self.nud_timer1.get() != 0u8) ? nud_timer1: self.nud_timer1.get() - 1u8,
                use1 ? nud_timer1: U::<29>::from(5 * T::AGE_CYCLES - 1),
                fired.bit(1) ? {
                    nud_count1: self.nud_count1.get() + 1u8,
                    nud_timer1: U::<29>::from(T::ND_TIMEOUT - 1),
                },
                stop1 ? { nud_count1: U::<2>::from(0u8), nud_timer1: U::<29>::from(0u8) },
                expire1 & !fl ? age1: U::<8>::from(128u8),
                w1 ? { v1: Bit::One, ip1: l.ip, mac1: l.mac },
                new1 | action1.bit(1) ? router1: l.router,
                new1 ? stale1: l.stale,
                action1.bit(2) ? stale1: Bit::One,
                action1.bit(3) ? stale1: Bit::Zero,
                w1 | action1.bit(3) ? age1: U::<8>::from(0u8),

                age2: cache_age(self.age2.get(), age_tick, fl | active.bit(2) | use2),
                age_tick & fresh2 & Bit::from(self.age2.get() + 1u8 == self.reach2.get().zext::<8>()) ? stale2: Bit::One,
                w2 | action2.bit(3) ? reach2: sample,
                Bit::from(self.nud_timer2.get() != 0u8) ? nud_timer2: self.nud_timer2.get() - 1u8,
                use2 ? nud_timer2: U::<29>::from(5 * T::AGE_CYCLES - 1),
                fired.bit(2) ? {
                    nud_count2: self.nud_count2.get() + 1u8,
                    nud_timer2: U::<29>::from(T::ND_TIMEOUT - 1),
                },
                stop2 ? { nud_count2: U::<2>::from(0u8), nud_timer2: U::<29>::from(0u8) },
                expire2 & !fl ? age2: U::<8>::from(128u8),
                w2 ? { v2: Bit::One, ip2: l.ip, mac2: l.mac },
                new2 | action2.bit(1) ? router2: l.router,
                new2 ? stale2: l.stale,
                action2.bit(2) ? stale2: Bit::One,
                action2.bit(3) ? stale2: Bit::Zero,
                w2 | action2.bit(3) ? age2: U::<8>::from(0u8),

                age3: cache_age(self.age3.get(), age_tick, fl | active.bit(3) | use3),
                age_tick & fresh3 & Bit::from(self.age3.get() + 1u8 == self.reach3.get().zext::<8>()) ? stale3: Bit::One,
                w3 | action3.bit(3) ? reach3: sample,
                Bit::from(self.nud_timer3.get() != 0u8) ? nud_timer3: self.nud_timer3.get() - 1u8,
                use3 ? nud_timer3: U::<29>::from(5 * T::AGE_CYCLES - 1),
                fired.bit(3) ? {
                    nud_count3: self.nud_count3.get() + 1u8,
                    nud_timer3: U::<29>::from(T::ND_TIMEOUT - 1),
                },
                stop3 ? { nud_count3: U::<2>::from(0u8), nud_timer3: U::<29>::from(0u8) },
                expire3 & !fl ? age3: U::<8>::from(128u8),
                w3 ? { v3: Bit::One, ip3: l.ip, mac3: l.mac },
                new3 | action3.bit(1) ? router3: l.router,
                new3 ? stale3: l.stale,
                action3.bit(2) ? stale3: Bit::One,
                action3.bit(3) ? stale3: Bit::Zero,
                w3 | action3.bit(3) ? age3: U::<8>::from(0u8),
                insert & !any_hit ? rr: rr + 1,
                w0 | w1 | w2 | w3 ? { m_have: Bit::One, m_lip: l.ip, m_lmac: l.mac },
                m_fl: fl,
                fl ? {
                    stale0: Bit::Zero, stale1: Bit::Zero, stale2: Bit::Zero, stale3: Bit::Zero,
                    router0: Bit::Zero, router1: Bit::Zero, router2: Bit::Zero, router3: Bit::Zero,
                    v0: Bit::Zero,
                    v1: Bit::Zero,
                    v2: Bit::Zero,
                    v3: Bit::Zero,
                    rr: U::<2>::from(0u8),
                },
            });
        }
    }
}
