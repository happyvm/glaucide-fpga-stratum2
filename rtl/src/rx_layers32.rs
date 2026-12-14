// SPDX-License-Identifier: Apache-2.0
//! Fully word-wide IP/UDP receive composition; only metadata is adapted.
use super::comp::{chan, join2, tie, DefaultClock, In, Rx, Tx, Unit};
use super::eth_rx::EthMeta;
use super::ip_rx32::{Desc4, Desc6, IpClass32, IpDesc32};
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::prefix32::{PrefixHead32, PrefixStrip32};
use super::stream::Meta;
use super::stream32::FrameWord32;
use super::udp32_compat::{Meta4, Meta6};
use super::udp_rx32::UdpRx32;
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace, Default)]
pub struct Ipv4Rx32 {
    // Ten 16-bit words sum to at most 655350, which fits in 20 bits.
    pub prefix: PrefixStrip32<20, 20>,
    pub core: IpClass32<false>,
    pub mi: Desc4,
    pub mu: Desc4,
}
#[lower]
impl
    Unit<
        (Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>),
        (Tx<IpMeta>, Tx<FrameWord32>, Tx<IpMeta>, Tx<FrameWord32>),
    > for Ipv4Rx32
{
    async fn run(
        &mut self,
        (em, words, ip): (Rx<EthMeta>, Rx<FrameWord32>, In<U<32>>),
        (im, iw, um, uw): (Tx<IpMeta>, Tx<FrameWord32>, Tx<IpMeta>, Tx<FrameWord32>),
    ) {
        let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<IpDesc32, DefaultClock>();
        let (ut, ur) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.prefix.run(words, (ht, pt)),
            join2(
                self.core.run(
                    (
                        em,
                        hr,
                        pr,
                        ip,
                        tie(U::<128>::from(0u8)),
                        tie(U::<128>::from(0u8)),
                        tie(Bit::Zero),
                        tie(U::<24>::from(0u8)),
                    ),
                    (it, iw, ut, uw),
                ),
                join2(self.mi.run(ir, im), self.mu.run(ur, um)),
            ),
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
pub struct Ipv6Rx32 {
    pub prefix: PrefixStrip32<40>,
    pub core: IpClass32<true>,
    pub mi: Desc6,
    pub mu: Desc6,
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
        ),
        (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<Ip6Meta>, Tx<FrameWord32>),
    > for Ipv6Rx32
{
    async fn run(
        &mut self,
        (em, words, ll, gua, gv, sn): (
            Rx<EthMeta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<24>>,
        ),
        (im, iw, um, uw): (Tx<Ip6Meta>, Tx<FrameWord32>, Tx<Ip6Meta>, Tx<FrameWord32>),
    ) {
        let (ht, hr) = chan::<PrefixHead32, DefaultClock>();
        let (pt, pr) = chan::<FrameWord32, DefaultClock>();
        let (it, ir) = chan::<IpDesc32, DefaultClock>();
        let (ut, ur) = chan::<IpDesc32, DefaultClock>();
        join2(
            self.prefix.run(words, (ht, pt)),
            join2(
                self.core.run(
                    (em, hr, pr, tie(U::<32>::from(0u8)), ll, gua, gv, sn),
                    (it, iw, ut, uw),
                ),
                join2(self.mi.run(ir, im), self.mu.run(ur, um)),
            ),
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
