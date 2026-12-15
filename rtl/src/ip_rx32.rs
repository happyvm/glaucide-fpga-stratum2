// SPDX-License-Identifier: Apache-2.0
//! Native fixed IPv4/IPv6 header admission and word payload trimming.
use super::comp::{mux, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::csum::csum_ok;
use super::eth_rx::EthMeta;
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::prefix32::PrefixHead32;
use super::stream32::{word_bytes, word_keep, FrameWord32};
use txhdl::types::{Bit, U};
use txhdl::{check, lower, with, Trace, Transaction as TransactionDerive, Value as ValueDerive};

#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct IpDesc32 {
    pub src: U<128>,
    pub dst: U<128>,
    pub proto: U<8>,
    pub len: U<16>,
    pub hop: U<8>,
    pub eth_src: U<48>,
    pub multicast: Bit,
    pub rx_ts: U<64>,
}
#[derive(Trace, Default)]
pub struct IpClass32<const V6: bool> {
    pub active: Reg<Bit>,
    pub icmp: Reg<Bit>,
    pub udp: Reg<Bit>,
    pub left: Reg<U<16>>,
    pub held: Reg<Bit>,
    pub data: Reg<U<32>>,
    pub keep: Reg<U<4>>,
}
#[lower]
impl<const V6: bool>
    Unit<
        (
            Rx<EthMeta>,
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
        ),
        (Tx<IpDesc32>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>),
    > for IpClass32<V6>
{
    async fn run(
        &mut self,
        (em, head, words, ip, ll, gua, gv, sn): (
            Rx<EthMeta>,
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<32>>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
        ),
        (im, iw, um, uw): (Tx<IpDesc32>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>),
    ) {
        loop {
            DefaultClock::rising().await;
            let h = head.head();
            let e = em.head();
            let v6 = Bit::from(V6);
            let src = mux(
                v6,
                h.data.slice::<128, 128>(),
                h.data.slice::<32, 32>().zext::<128>(),
            );
            let dst = mux(
                v6,
                h.data.slice::<0, 128>(),
                h.data.slice::<0, 32>().zext::<128>(),
            );
            let proto = mux(v6, h.data.slice::<264, 8>(), h.data.slice::<80, 8>());
            let hop = mux(v6, h.data.slice::<256, 8>(), h.data.slice::<88, 8>());
            let tl = h.data.slice::<128, 16>();
            let len = mux(v6, h.data.slice::<272, 16>(), tl - 20u8);
            let s4 = src.slice::<0, 32>();
            let hi = s4.slice::<24, 8>();
            let src4 = Bit::from(hi != 0u8)
                & Bit::from(hi != 127u8)
                & Bit::from(hi < 224u8)
                & Bit::from(s4 != ip.get());
            let valid4 = Bit::from(h.data.slice::<152, 8>() == 0x45u8)
                & !e.multicast
                & !e.src.bit(40)
                & Bit::from((h.data.slice::<96, 16>() & 0x3fffu16) == 0u8)
                & Bit::from(hop != 0u8)
                & Bit::from(tl > 20u8)
                & src4
                & Bit::from(dst.slice::<0, 32>() == ip.get())
                & csum_ok(h.sum);
            let own_ll = Bit::from(dst == ll.get());
            let own = (own_ll | (gv.get() & Bit::from(dst == gua.get()))) & !e.dst.bit(40);
            let snaddr =
                U::<128>::from(0xff0200000000000000000001ff000000u128) | sn.get().zext::<128>();
            let snmac = U::<48>::from(0x3333ff000000u64) | sn.get().zext::<48>();
            let solicited = Bit::from(dst == snaddr) & Bit::from(e.dst == snmac);
            let top = src.slice::<32, 96>();
            let low = src.slice::<0, 32>();
            let usrc = !(Bit::from(top == 0u8) & Bit::from(low <= 1u8))
                & Bit::from(top != 0xffffu32)
                & Bit::from(src != ll.get())
                & !(gv.get() & Bit::from(src == gua.get()));
            let valid6 = Bit::from(h.data.slice::<316, 4>() == 6u8)
                & !e.src.bit(40)
                & Bit::from(len != 0u8)
                & Bit::from(hop != 0u8)
                & Bit::from(src.slice::<120, 8>() != 0xffu8);
            let valid = h.complete & h.payload & mux(v6, valid6, valid4);
            let to_i = valid
                & mux(
                    v6,
                    Bit::from(proto == 58u8) & (own | solicited),
                    Bit::from(proto == 1u8),
                );
            let to_u = valid & Bit::from(proto == 17u8) & (!v6 | (own & usrc));
            let take_h = !self.active.get()
                & Bit::from(head.peek().is_some())
                & Bit::from(em.peek().is_some())
                & (!(to_i | to_u) | (to_i & im.ready()) | (to_u & um.ready()));
            let _ = head.recv_if(take_h);
            let _ = em.recv_if(take_h);
            let desc = IpDesc32 {
                src,
                dst,
                proto,
                len,
                hop,
                eth_src: e.src,
                multicast: v6 & solicited,
                rx_ts: e.ts,
            };
            if (take_h & to_i).to_bool() {
                im.send(desc);
            }
            if (take_h & to_u).to_bool() {
                // Admission proved dst is one of the local addresses. Build the
                // same value from configuration so constant bits do not fill
                // every UDP metadata queue. Keep the received dst for ICMP.
                let local_dst = mux(v6, mux(own_ll, ll.get(), gua.get()), ip.get().zext::<128>());
                um.send(IpDesc32 {
                    src,
                    dst: local_dst,
                    proto,
                    len,
                    hop,
                    eth_src: e.src,
                    multicast: v6 & solicited,
                    rx_ts: e.ts,
                });
            }
            let w = words.head();
            let count = word_bytes(w.keep).zext::<16>();
            let left = self.left.get();
            let fi = self.icmp.get();
            let fu = self.udp.get();
            let fwd = fi | fu;
            let held = self.held.get();
            let end = w.last | Bit::from(count >= left);
            let hold = !held & Bit::from(count >= left) & !w.last;
            let emit = fwd & mux(held, w.last, !hold);
            let room = (fi & iw.ready()) | (fu & uw.ready());
            let take = self.active.get() & Bit::from(words.peek().is_some()) & (!emit | room);
            let _ = words.recv_if(take);
            let keep = mux(
                Bit::from(count > left),
                word_keep(left.slice::<0, 3>()),
                w.keep,
            );
            let okeep = mux(held, self.keep.get(), keep);
            let olast = held | end;
            let ob = FrameWord32 {
                data: mux(held, self.data.get(), w.data),
                keep: okeep,
                last: olast,
                err: olast & (w.err | (!held & w.last & Bit::from(count < left))),
            };
            if (take & emit & fi).to_bool() {
                iw.send(ob);
            }
            if (take & emit & fu).to_bool() {
                uw.send(ob);
            }
            check!(
                !fwd | held | Bit::from(left > 0u8),
                "native IP forwarding has a positive remaining length"
            );
            check!(
                !(take & emit) | olast | Bit::from(okeep == 15u8),
                "FrameWord32: partial only with last"
            );
            with!(self <= {
                take_h ? {active:h.payload,icmp:to_i,udp:to_u,left:len,held:Bit::Zero},
                take&fwd& !held& !end ? left:left-count,
                take&fwd&hold ? {held:Bit::One,data:w.data,keep:keep},
                take&w.last ? {active:Bit::Zero,icmp:Bit::Zero,udp:Bit::Zero,held:Bit::Zero},
            });
        }
    }
}
#[derive(Trace, Default)]
pub struct Desc4 {}
#[lower]
impl Unit<Rx<IpDesc32>, Tx<IpMeta>> for Desc4 {
    async fn run(&mut self, inp: Rx<IpDesc32>, out: Tx<IpMeta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let m = inp.head();
            let _ = inp.recv_if(take);
            if take.to_bool() {
                out.send(IpMeta {
                    src: m.src.slice::<0, 32>(),
                    dst: m.dst.slice::<0, 32>(),
                    proto: m.proto,
                    len: m.len,
                    eth_src: m.eth_src,
                    ttl: m.hop,
                    rx_ts: m.rx_ts,
                });
            }
        }
    }
}
#[derive(Trace, Default)]
pub struct Desc6 {}
#[lower]
impl Unit<Rx<IpDesc32>, Tx<Ip6Meta>> for Desc6 {
    async fn run(&mut self, inp: Rx<IpDesc32>, out: Tx<Ip6Meta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let m = inp.head();
            let _ = inp.recv_if(take);
            if take.to_bool() {
                out.send(Ip6Meta {
                    src: m.src,
                    dst: m.dst,
                    next: m.proto,
                    len: m.len,
                    hop: m.hop,
                    eth_src: m.eth_src,
                    multicast: m.multicast,
                    rx_ts: m.rx_ts,
                });
            }
        }
    }
}
