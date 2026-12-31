// SPDX-License-Identifier: Apache-2.0
//! IPv6 receive metadata and protocol numbers.
use txhdl::types::{Bit, U};
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

pub const NH_ICMPV6: u8 = 58;
pub const NH_UDP: u8 = 17;

/// Parsed IPv6 header of a forwarded packet, one per packet, before its
/// first payload byte.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct Ip6Meta {
    pub src: U<128>,
    pub dst: U<128>,
    /// Next header (58 or 17).
    pub next: U<8>,
    /// Payload length in bytes, IPv6 header excluded.
    pub len: U<16>,
    pub hop: U<8>,
    /// Source MAC of the frame (the reply goes there; no NDP table).
    pub eth_src: U<48>,
    /// The destination is a multicast address (solicited-node group).
    pub multicast: Bit,
    /// Receive timestamp of the frame (copied from `EthMeta.ts`).
    pub rx_ts: U<64>,
    /// Clock generation captured with this timestamp at RX SFD.
    pub rx_epoch: U<16>,
}
