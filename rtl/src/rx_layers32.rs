// SPDX-License-Identifier: Apache-2.0
//! Fully word-wide IP/UDP receive composition; only metadata is adapted.
use super::comp::{chan, join2, signal, tie, Clock, DefaultClock, In, Out, Rx, Tx, Unit};
use super::eth_rx::EthMeta;
use super::ip_rx32::{Desc4, Desc6, IpClass32, IpDesc32};
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::prefix32::{PrefixHead32, PrefixStrip32};
use super::stream::Meta;
use super::stream32::FrameWord32;
use super::udp_meta32::{Meta4, Meta6};
use super::udp_rx32::{UdpRx32, UdpRx32Of};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace, Default)]
pub struct Ipv4Datagrams32 {
    // Ten 16-bit words sum to at most 655350, which fits in 20 bits.
    pub prefix: PrefixStrip32<20, 20>,
    pub core: IpClass32<false>,
    pub mi: Desc4,
}
#[lower]
impl
    Unit<
        (Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>, In<U<32>>),
        (Tx<IpMeta>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>,
            Out<U<128>>, Out<U<48>>, Out<U<52>>),
    > for Ipv4Datagrams32
{
    async fn run(
        &mut self,
        (em, words, ip, netmask): (Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>, In<U<32>>),
        (im, iw, um, uw, quote4, mac4, observe4): (
            Tx<IpMeta>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>,
            Out<U<128>>, Out<U<48>>, Out<U<52>>,
        ),
    ) {
        let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.prefix.run(words, (ht, pt)),
            join2(
                self.core.run(
                    (
                        em,
                        hr,
                        pr,
                        ip,
                        netmask,
                        tie(U::<128>::from(0u8)),
                        tie(U::<128>::from(0u8)),
                        tie(Bit::Zero),
                        tie(U::<24>::from(0u8)),
                        tie(U::<2>::from(0u8)),
                    ),
                    (it, iw, um, uw, quote4, mac4, observe4),
                ),
                self.mi.run(ir, im),
            ),
        )
        .await;
    }
}
#[derive(Trace, Default)]
pub struct Ipv4Rx32 {
    pub datagrams: Ipv4Datagrams32,
    pub metadata: Desc4,
}
#[lower]
impl Unit<(Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>, In<U<32>>), (Tx<IpMeta>, Tx<FrameWord32>, Tx<IpMeta>, Tx<FrameWord32>)> for Ipv4Rx32 {
    async fn run(
        &mut self,
        (em, words, ip, netmask): (Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>, In<U<32>>),
        (im, iw, um, uw): (Tx<IpMeta>, Tx<FrameWord32>, Tx<IpMeta>, Tx<FrameWord32>),
    ) {
        let (quote4, _quote) = signal::<U<128>, DefaultClock>();
        let (mac4, _mac) = signal::<U<48>, DefaultClock>();
        let (observe4, _obs) = signal::<U<52>, DefaultClock>();
        let (tx, rx) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.datagrams.run((em, words, ip, netmask), (im, iw, tx, uw, quote4, mac4, observe4)),
            self.metadata.run(rx, um),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Udp4Native32 {
    pub metadata: Meta4,
    pub native: UdpRx32,
}
#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameWord32>), (Tx<Meta>, Tx<FrameWord32>)> for Udp4Native32 {
    async fn run(
        &mut self,
        (meta, words): (Rx<IpMeta>, Rx<FrameWord32>),
        (om, op): (Tx<Meta>, Tx<FrameWord32>),
    ) {
        let (mt, mr) = chan::<Meta, DefaultClock>();
        join2(
            self.metadata.run(meta, mt),
            self.native
                .run((mr, words, tie(U::<16>::from(123u16))), (om, op)),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Ipv6Datagrams32 {
    pub prefix: PrefixStrip32<40>,
    pub core: IpClass32<true>,
    pub mi: Desc6,
}
#[lower]
impl
    Unit<
        (
            Rx<EthMeta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
            In<U<2>>,
        ),
        (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>),
    > for Ipv6Datagrams32
{
    async fn run(
        &mut self,
        (em, words, ll, gua, gv, sn, assigned): (
            Rx<EthMeta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
            In<U<2>>,
        ),
        (im, iw, um, uw): (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<IpDesc32>, Tx<FrameWord32>),
    ) {
        let (quote4, _quote) = signal::<U<128>, DefaultClock>();
        let (mac4, _mac) = signal::<U<48>, DefaultClock>();
        let (observe4, _obs) = signal::<U<52>, DefaultClock>();
        let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.prefix.run(words, (ht, pt)),
            join2(
                self.core.run(
                    (
                        em, hr, pr, tie(U::<32>::from(0u8)), tie(U::<32>::from(0u8)),
                        ll, gua, gv, sn, assigned,
                    ),
                    (it, iw, um, uw, quote4, mac4, observe4),
                ),
                self.mi.run(ir, im),
            ),
        )
        .await;
    }
}
#[derive(Trace, Default)]
pub struct Ipv6Rx32 {
    pub datagrams: Ipv6Datagrams32,
    pub metadata: Desc6,
}
#[lower]
impl Unit<(Rx<EthMeta>, Rx<FrameWord32>, In<U<128>>, In<U<128>>, In<Bit>, In<U<24>>), (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<Ip6Meta>, Tx<FrameWord32>)> for Ipv6Rx32 {
    async fn run(
        &mut self,
        (em, words, ll, gua, gv, sn): (Rx<EthMeta>, Rx<FrameWord32>, In<U<128>>, In<U<128>>, In<Bit>, In<U<24>>),
        (im, iw, um, uw): (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<Ip6Meta>, Tx<FrameWord32>),
    ) {
        let (tx, rx) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.datagrams.run((em, words, ll, gua, gv, sn, tie(U::<2>::from(3u8))), (im, iw, tx, uw)),
            self.metadata.run(rx, um),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Udp6Native32 {
    pub metadata: Meta6,
    pub native: UdpRx32,
}
#[lower]
impl Unit<(Rx<Ip6Meta>, Rx<FrameWord32>), (Tx<Meta>, Tx<FrameWord32>)> for Udp6Native32 {
    async fn run(
        &mut self,
        (meta, words): (Rx<Ip6Meta>, Rx<FrameWord32>),
        (om, op): (Tx<Meta>, Tx<FrameWord32>),
    ) {
        let (mt, mr) = chan::<Meta, DefaultClock>();
        join2(
            self.metadata.run(meta, mt),
            self.native
                .run((mr, words, tie(U::<16>::from(123u16))), (om, op)),
        )
        .await;
    }
}

/// Convert the IP classifier's descriptor directly to the UDP input metadata.
#[derive(Trace, Default)]
pub struct DatagramMeta32<const V6: bool> {}
#[lower]
impl<const V6: bool> Unit<Rx<IpDesc32>, Tx<Meta>> for DatagramMeta32<V6> {
    async fn run(&mut self, inp: Rx<IpDesc32>, out: Tx<Meta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let m = inp.head();
            let _ = inp.recv_if(take);
            if take.to_bool() {
                out.send(Meta {
                    family: Bit::from(V6),
                    src: m.src,
                    dst: m.dst,
                    sport: U::<16>::from(0u8),
                    dport: U::<16>::from(0u8),
                    len: m.len,
                    eth_src: m.eth_src,
                    rx_ts: m.rx_ts,
                    rx_epoch: m.rx_epoch,
                });
            }
        }
    }
}

#[derive(Trace, Default)]
pub struct UdpDatagrams32<const V6: bool, const NTP_EPHEMERAL: bool = false> {
    pub metadata: DatagramMeta32<V6>,
    pub native: UdpRx32Of<NTP_EPHEMERAL>,
}
#[lower]
impl<const V6: bool, const NTP_EPHEMERAL: bool> Unit<(Rx<IpDesc32>, Rx<FrameWord32>), (Tx<Meta>, Tx<FrameWord32>)>
    for UdpDatagrams32<V6, NTP_EPHEMERAL>
{
    async fn run(
        &mut self,
        (meta, words): (Rx<IpDesc32>, Rx<FrameWord32>),
        (om, op): (Tx<Meta>, Tx<FrameWord32>),
    ) {
        let (mt, mr) = chan::<Meta, DefaultClock>();
        join2(
            self.metadata.run(meta, mt),
            self.native
                .run((mr, words, tie(U::<16>::from(123u16))), (om, op)),
        )
        .await;
    }
}
