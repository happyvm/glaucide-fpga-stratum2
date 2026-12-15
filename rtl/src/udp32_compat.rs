// SPDX-License-Identifier: Apache-2.0
//! Temporary byte boundaries for integrating the native UDP receiver.
//! These adapters do not make the IP or NTP engines native32. They let the
//! real client/server exercise the new UDP/checksum blocks while those
//! neighbouring engines are migrated independently.
use super::comp::{chan, join2, tie, Clock, DefaultClock, Rx, Tx, Unit};
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::stream::{FrameByte, Meta};
use super::stream32::{FrameWord32, Pack32, Unpack32};
use super::udp_rx32::UdpRx32;
use txhdl::types::{Bit, U};
use txhdl::{lower, Trace};

#[derive(Trace, Default)]
pub struct Meta4 {}
#[lower]
impl Unit<Rx<IpMeta>, Tx<Meta>> for Meta4 {
    async fn run(&mut self, inp: Rx<IpMeta>, out: Tx<Meta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(take);
            let m = inp.head();
            if take.to_bool() {
                out.send(Meta {
                    family: Bit::Zero,
                    src: m.src.zext::<128>(),
                    dst: m.dst.zext::<128>(),
                    sport: U::<16>::from(0u8),
                    dport: U::<16>::from(0u8),
                    len: m.len,
                    eth_src: m.eth_src,
                    rx_ts: m.rx_ts,
                });
            }
        }
    }
}
#[derive(Trace, Default)]
pub struct Meta6 {}
#[lower]
impl Unit<Rx<Ip6Meta>, Tx<Meta>> for Meta6 {
    async fn run(&mut self, inp: Rx<Ip6Meta>, out: Tx<Meta>) {
        loop {
            DefaultClock::rising().await;
            let take = out.ready() & Bit::from(inp.peek().is_some());
            let _ = inp.recv_if(take);
            let m = inp.head();
            if take.to_bool() {
                out.send(Meta {
                    family: Bit::One,
                    src: m.src,
                    dst: m.dst,
                    sport: U::<16>::from(0u8),
                    dport: U::<16>::from(0u8),
                    len: m.len,
                    eth_src: m.eth_src,
                    rx_ts: m.rx_ts,
                });
            }
        }
    }
}

#[derive(Trace, Default)]
pub struct Udp4Compat32 {
    pub metadata: Meta4,
    pub pack: Pack32<DefaultClock>,
    pub native: UdpRx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<IpMeta>, Rx<FrameByte>), (Tx<Meta>, Tx<FrameByte>)> for Udp4Compat32 {
    async fn run(
        &mut self,
        (meta, data): (Rx<IpMeta>, Rx<FrameByte>),
        (out_meta, out): (Tx<Meta>, Tx<FrameByte>),
    ) {
        let (mtx, mrx) = chan::<Meta, DefaultClock>();
        let (wtx, wrx) = chan::<FrameWord32, DefaultClock>();
        let (ptx, prx) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.metadata.run(meta, mtx),
            join2(
                self.pack.run(data, wtx),
                join2(
                    self.native
                        .run((mrx, wrx, tie(U::<16>::from(123u16))), (out_meta, ptx)),
                    self.unpack.run(prx, out),
                ),
            ),
        )
        .await;
    }
}
#[derive(Trace, Default)]
pub struct Udp6Compat32 {
    pub metadata: Meta6,
    pub pack: Pack32<DefaultClock>,
    pub native: UdpRx32,
    pub unpack: Unpack32<DefaultClock>,
}
#[lower]
impl Unit<(Rx<Ip6Meta>, Rx<FrameByte>), (Tx<Meta>, Tx<FrameByte>)> for Udp6Compat32 {
    async fn run(
        &mut self,
        (meta, data): (Rx<Ip6Meta>, Rx<FrameByte>),
        (out_meta, out): (Tx<Meta>, Tx<FrameByte>),
    ) {
        let (mtx, mrx) = chan::<Meta, DefaultClock>();
        let (wtx, wrx) = chan::<FrameWord32, DefaultClock>();
        let (ptx, prx) = chan::<FrameWord32, DefaultClock>();
        join2(
            self.metadata.run(meta, mtx),
            join2(
                self.pack.run(data, wtx),
                join2(
                    self.native
                        .run((mrx, wrx, tie(U::<16>::from(123u16))), (out_meta, ptx)),
                    self.unpack.run(prx, out),
                ),
            ),
        )
        .await;
    }
}
