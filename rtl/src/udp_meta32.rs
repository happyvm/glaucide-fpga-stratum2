// SPDX-License-Identifier: Apache-2.0
//! Map IPv4/IPv6 packet metadata to the shared UDP metadata format.
use super::comp::{Clock, DefaultClock, Rx, Tx, Unit};
use super::ipv4_rx::IpMeta;
use super::ipv6_rx::Ip6Meta;
use super::stream::Meta;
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
                    rx_epoch: m.rx_epoch,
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
                    rx_epoch: m.rx_epoch,
                });
            }
        }
    }
}
