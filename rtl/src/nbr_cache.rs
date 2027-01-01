// SPDX-License-Identifier: Apache-2.0
//! IPv6 neighbor cache (task T3.6), domain `DefaultClock`: 4 entries
//! (IPv6 address to MAC), the IPv6 counterpart of the cache of `arp.rs`.
//!
//! # Ports
//!
//! Inputs: `learn` (`Rx<NdLearn>`, from `icmpv6`), `lookup` (`Rx<U<128>>`,
//! the address the NTP client wants the MAC of), `flush` (`In<Bit>`, wire).
//! Output: `rsp` (`Tx<ArpEntry>`, `super::arp::ArpEntry`).
//! Addresses are `U<128>` with the first wire byte in the most significant
//! byte, MACs as in `eth_rx`.
//!
//! # Behaviour
//!
//! * `learn` is issued only for a pending target with a valid address option.
//!   The advertisement carries the router bit and whether the mapping is
//!   provisional. It is always taken (never held back). If `ip` is already in a
//!   valid entry, that entry is updated in place (a MAC change replaces the old
//!   one; no duplicate address ever exists). Otherwise the entry at the
//!   round-robin pointer `rr` is replaced (valid or not) and `rr` advances
//!   (0, 1, 2, 3, 0, ...); the fifth distinct address evicts the first. An
//!   update in place does not move `rr`. The address `::` is stored like any
//!   other (the producer, `icmpv6`, never learns it).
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
//! * On the 128th one-second network clock tick after the write, the
//!   mapping expires. For STALE, the first lookup can use the mapping but
//!   starts a bounded delay of five to six seconds, capped by the original
//!   expiry. A further lookup after expiry requires fresh resolution.
//!   Static next hops do not use Router Discovery or autonomous NUD probes.
//!
//! # Integration
//!
//! Inputs and outputs on registered channels or FIFOs (never port to port).
use super::arp::{cache_age, ArpEntry, ArpTiming, Board};
use std::marker::PhantomData;
use super::comp::{mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::icmpv6::NdLearn;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

pub type NbrCache = NbrCacheWith<Board>;

#[derive(Trace, Default)]
pub struct NbrCacheWith<T: ArpTiming> {
    _timing: PhantomData<T>,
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
impl<T: ArpTiming> Unit<(Rx<NdLearn>, Rx<U<128>>, In<Bit>), (Tx<ArpEntry>,)> for NbrCacheWith<T> {
    async fn run(
        &mut self,
        (learn, lookup, flush): (Rx<NdLearn>, Rx<U<128>>, In<Bit>),
        (rsp,): (Tx<ArpEntry>,),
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
            let w0 = ln & (lh0 | (!any_hit & Bit::from(rr == 0)));
            let w1 = ln & (lh1 | (!any_hit & Bit::from(rr == 1)));
            let w2 = ln & (lh2 | (!any_hit & Bit::from(rr == 2)));
            let w3 = ln & (lh3 | (!any_hit & Bit::from(rr == 3)));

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
            // Keep the first use even under output stalls. Never let a
            // concurrent lookup age a new mapping learned on this edge.
            let use0 = !fl & lk_take & k0 & self.stale0.get();
            let use1 = !fl & lk_take & k1 & self.stale1.get();
            let use2 = !fl & lk_take & k2 & self.stale2.get();
            let use3 = !fl & lk_take & k3 & self.stale3.get();
            let lmac = mux(
                k0,
                mac0,
                mux(k1, mac1, mux(k2, mac2, mux(k3, mac3, U::<48>::from(0u8)))),
            );
            if lk_take.to_bool() {
                rsp.send(ArpEntry {
                    found: lfound,
                    mac: lmac,
                });
            }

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
            cover!(ln & any_hit, "an address is updated in place");
            cover!(ln & !any_hit & fl, "a learn is lost to a flush");
            cover!(
                ln & !any_hit & Bit::from(rr == 3u8) & v0 & v1 & v2 & v3,
                "the fifth address evicts the first"
            );

            with!(self <= {
                age_div: mux(age_tick, U::<27>::from(0u8), age_div + U::<27>::from(1u8)),
                age0: cache_age(self.age0.get(), age_tick, fl),
                age1: cache_age(self.age1.get(), age_tick, fl),
                age2: cache_age(self.age2.get(), age_tick, fl),
                age3: cache_age(self.age3.get(), age_tick, fl),
                use0 ? stale0: Bit::Zero,
                use0 & Bit::from(self.age0.get() < 122u8) ? age0: U::<8>::from(122u8),
                w0 ? { v0: Bit::One, ip0: l.ip, mac0: l.mac, stale0: l.stale, router0: l.router, age0: U::<8>::from(0u8) },
                use1 ? stale1: Bit::Zero,
                use1 & Bit::from(self.age1.get() < 122u8) ? age1: U::<8>::from(122u8),
                w1 ? { v1: Bit::One, ip1: l.ip, mac1: l.mac, stale1: l.stale, router1: l.router, age1: U::<8>::from(0u8) },
                use2 ? stale2: Bit::Zero,
                use2 & Bit::from(self.age2.get() < 122u8) ? age2: U::<8>::from(122u8),
                w2 ? { v2: Bit::One, ip2: l.ip, mac2: l.mac, stale2: l.stale, router2: l.router, age2: U::<8>::from(0u8) },
                use3 ? stale3: Bit::Zero,
                use3 & Bit::from(self.age3.get() < 122u8) ? age3: U::<8>::from(122u8),
                w3 ? { v3: Bit::One, ip3: l.ip, mac3: l.mac, stale3: l.stale, router3: l.router, age3: U::<8>::from(0u8) },
                ln & !any_hit ? rr: rr + 1,
                ln ? { m_have: Bit::One, m_lip: l.ip, m_lmac: l.mac },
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
