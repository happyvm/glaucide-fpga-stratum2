// SPDX-License-Identifier: Apache-2.0
//! Native Ethernet header classification and two-lane realignment.
use super::comp::{chan, join2, Clock, DefaultClock, In, Reg, Rx, Tx, Unit};
use super::eth_rx::{EthMeta, ET_ARP, ET_IPV4, ET_IPV6};
use super::prefix32::{PrefixHead32, PrefixStrip32};
use super::stream::RxStamp;
use super::stream32::FrameWord32;
use txhdl::types::{Bit, U};
use txhdl::{check, cover, lower, with, Trace};

#[derive(Trace, Default)]
pub struct EthClass32 {
    pub active: Reg<Bit>,
    pub arp: Reg<Bit>,
    pub v4: Reg<Bit>,
    pub v6: Reg<Bit>,
}
#[lower]
impl
    Unit<
        (
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<48>>,
            In<U<24>>,
            Rx<RxStamp>,
        ),
        (
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
        ),
    > for EthClass32
{
    async fn run(
        &mut self,
        (head, words, local, sn, stamps): (
            Rx<PrefixHead32>,
            Rx<FrameWord32>,
            In<U<48>>,
            In<U<24>>,
            Rx<RxStamp>,
        ),
        (am, ap, vm, vp, sm, sp): (
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
        ),
    ) {
        loop {
            DefaultClock::rising().await;
            let h = head.head();
            let dst = h.data.slice::<80, 48>();
            let src = h.data.slice::<32, 48>();
            let et = h.data.slice::<16, 16>();
            let own = Bit::from(dst == local.get());
            let bcast = Bit::from(dst == 0xffffffffffffu64);
            let v6group = Bit::from(dst == 0x333300000001u64)
                | Bit::from(dst == (U::<48>::from(0x3333ff000000u64) | sn.get().zext::<48>()));
            let a = Bit::from(et == ET_ARP) & (own | bcast);
            let v = Bit::from(et == ET_IPV4) & (own | bcast);
            let s = Bit::from(et == ET_IPV6) & (own | v6group);
            let valid = h.complete & h.payload;
            let room =
                !valid | (!(a | v | s)) | (a & am.ready()) | (v & vm.ready()) | (s & sm.ready());
            let take = !self.active.get()
                & Bit::from(head.peek().is_some())
                & Bit::from(stamps.peek().is_some())
                & room;
            let _ = head.recv_if(take);
            let stamp = stamps.recv_if(take).unwrap_or_default();
            let meta = EthMeta {
                dst,
                src,
                ethertype: et,
                multicast: dst.bit(40),
                ts: stamp.slice::<0, 64>(),
                rx_epoch: stamp.slice::<64, 16>(),
            };
            if (take & valid & a).to_bool() {
                am.send(meta);
            }
            if (take & valid & v).to_bool() {
                vm.send(meta);
            }
            if (take & valid & s).to_bool() {
                sm.send(meta);
            }
            let fa = self.arp.get();
            let fv = self.v4.get();
            let fs = self.v6.get();
            check!(
                !(fa & fv) & !(fa & fs) & !(fv & fs),
                "native Ethernet forwards to at most one class"
            );
            check!(!(fa | fv | fs) | self.active.get(), "an Ethernet class is retained only inside a frame");
            check!(!(take & valid & a) | (Bit::from(et == ET_ARP) & (own | bcast)), "ARP admission requires its EtherType and local or broadcast destination");
            check!(!(take & valid & v) | (Bit::from(et == ET_IPV4) & (own | bcast)), "IPv4 admission requires its EtherType and local or broadcast destination");
            check!(!(take & valid & s) | (Bit::from(et == ET_IPV6) & (own | v6group)), "IPv6 admission requires its EtherType and local or supported multicast destination");
            check!(!take | !self.active.get(), "new Ethernet metadata cannot overtake the current payload");
            cover!(take & valid & a, "an ARP frame is classified");
            cover!(take & valid & v, "an IPv4 frame is classified");
            cover!(take & valid & s, "an IPv6 frame is classified");
            cover!(take & valid & !(a | v | s), "a foreign or unsupported Ethernet frame is drained");
            let pass = self.active.get()
                & Bit::from(words.peek().is_some())
                & (!(fa | fv | fs) | (fa & ap.ready()) | (fv & vp.ready()) | (fs & sp.ready()));
            let w = words.head();
            let _ = words.recv_if(pass);
            if (pass & fa).to_bool() {
                ap.send(w);
            }
            if (pass & fv).to_bool() {
                vp.send(w);
            }
            if (pass & fs).to_bool() {
                sp.send(w);
            }
            with!(self <= {
                take ? {active:h.payload,arp:valid&a,v4:valid&v,v6:valid&s},
                pass&w.last ? {active:Bit::Zero,arp:Bit::Zero,v4:Bit::Zero,v6:Bit::Zero},
            });
        }
    }
}
#[derive(Trace, Default)]
pub struct EthRx32 {
    pub prefix: PrefixStrip32<14>,
    pub classify: EthClass32,
}
#[lower]
impl
    Unit<
        (Rx<FrameWord32>, In<U<48>>, In<U<24>>, Rx<RxStamp>),
        (
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
        ),
    > for EthRx32
{
    async fn run(
        &mut self,
        (frames, mac, sn, stamps): (Rx<FrameWord32>, In<U<48>>, In<U<24>>, Rx<RxStamp>),
        (am, ap, vm, vp, sm, sp): (
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
            Tx<EthMeta>,
            Tx<FrameWord32>,
        ),
    ) {
        let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.prefix.run(frames, (ht, pt)),
            self.classify
                .run((hr, pr, mac, sn, stamps), (am, ap, vm, vp, sm, sp)),
        )
        .await;
    }
}
