// SPDX-License-Identifier: Apache-2.0
//! Low-rate ARP/ICMP control branches. The NTP data path never enters these gearboxes.
use super::arp::{Arp, ArpEntry};
use super::comp::{chan, join2, DefaultClock, In, Rx, Tx, Unit};
use super::eth_rx::EthMeta;
use super::eth_tx::EthHdr;
use super::icmp_echo::IcmpEcho;
use super::icmpv6::{Icmpv6, NdLearn};
use super::ipv4_rx::IpMeta;
use super::ipv4_tx::IpTxReq;
use super::ipv6_rx::Ip6Meta;
use super::ipv6_tx::Ip6TxReq;
use super::stream::FrameByte;
use super::stream32::{FrameWord32, Pack32, Unpack32};
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace, Default)]
pub struct ArpControl32 {
    pub native: Arp,
    pub unpack: Unpack32<DefaultClock>,
    pub pack: Pack32<DefaultClock>,
}
#[lower]
impl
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
    > for ArpControl32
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
        let (byte_tx, byte_rx) = chan::<FrameByte, DefaultClock>();
        let (reply_tx, reply_rx) = chan::<FrameByte, DefaultClock>();
        join2(
            self.unpack.run(payload, byte_tx),
            join2(
                self.native.run(
                    (meta, byte_rx, local_mac, local_ip, resolve, lookup, flush),
                    (hdr, reply_tx, lookup_rsp),
                ),
                self.pack.run(reply_rx, out_payload),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Icmp4Control32 {
    pub native: IcmpEcho,
    pub unpack: Unpack32<DefaultClock>,
    pub pack: Pack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameWord32>), (Tx<IpTxReq>, Tx<FrameWord32>)> for Icmp4Control32 {
    async fn run(
        &mut self,
        (meta, payload): (Rx<IpMeta>, Rx<FrameWord32>),
        (req, out_payload): (Tx<IpTxReq>, Tx<FrameWord32>),
    ) {
        let (byte_tx, byte_rx) = chan::<FrameByte, DefaultClock>();
        let (reply_tx, reply_rx) = chan::<FrameByte, DefaultClock>();
        join2(
            self.unpack.run(payload, byte_tx),
            join2(
                self.native.run((meta, byte_rx), (req, reply_tx)),
                self.pack.run(reply_rx, out_payload),
            ),
        )
        .await;
    }
}

#[derive(Trace, Default)]
pub struct Icmp6Control32 {
    pub native: Icmpv6,
    pub unpack: Unpack32<DefaultClock>,
    pub pack: Pack32<DefaultClock>,
}
#[lower]
impl
    Unit<
        (
            Rx<Ip6Meta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            Rx<U<128>>,
        ),
        (Tx<Ip6TxReq>, Tx<FrameWord32>, Tx<NdLearn>),
    > for Icmp6Control32
{
    async fn run(
        &mut self,
        (meta, payload, local_ll, local_gua, gua_valid, local_mac, resolve): (
            Rx<Ip6Meta>,
            Rx<FrameWord32>,
            In<U<128>>,
            In<U<128>>,
            In<Bit>,
            In<U<48>>,
            Rx<U<128>>,
        ),
        (req, out_payload, learn): (Tx<Ip6TxReq>, Tx<FrameWord32>, Tx<NdLearn>),
    ) {
        let (byte_tx, byte_rx) = chan::<FrameByte, DefaultClock>();
        let (reply_tx, reply_rx) = chan::<FrameByte, DefaultClock>();
        join2(
            self.unpack.run(payload, byte_tx),
            join2(
                self.native.run(
                    (
                        meta, byte_rx, local_ll, local_gua, gua_valid, local_mac, resolve,
                    ),
                    (req, reply_tx, learn),
                ),
                self.pack.run(reply_rx, out_payload),
            ),
        )
        .await;
    }
}
