// SPDX-License-Identifier: Apache-2.0
//! IPv4 receive metadata and protocol numbers.
use txhdl::types::U;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

pub const PROTO_ICMP: u8 = 1;
pub const PROTO_UDP: u8 = 17;

/// Parsed IPv4 header of a forwarded packet, one per packet, before its
/// first payload byte.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct IpMeta {
    pub src: U<32>,
    pub dst: U<32>,
    pub proto: U<8>,
    /// Payload length in bytes, IPv4 header excluded.
    pub len: U<16>,
    /// Source MAC of the frame (the reply goes there; no ARP table).
    pub eth_src: U<48>,
    pub ttl: U<8>,
    /// Receive timestamp of the frame (copied from `EthMeta.ts`).
    pub rx_ts: U<64>,
    /// Clock generation captured with this timestamp at RX SFD.
    pub rx_epoch: U<16>,
}
