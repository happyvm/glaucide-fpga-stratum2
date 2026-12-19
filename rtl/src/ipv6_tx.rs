// SPDX-License-Identifier: Apache-2.0
//! IPv6 transmit request metadata.
use txhdl::types::U;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// EtherType of IPv6.
pub const ET_IPV6: u16 = 0x86DD;
/// Largest payload we send (1500 - 40).
pub const MAX_PAYLOAD: u16 = 1460;

/// One packet to build, supplied once per packet.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct Ip6TxReq {
    /// Ethernet destination; first wire byte in the most significant byte.
    pub dst_mac: U<48>,
    pub dst_ip: U<128>,
    /// Source address of the packet (chosen by the caller).
    pub src_ip: U<128>,
    /// Next header (58 ICMPv6, 17 UDP).
    pub next: U<8>,
    /// Payload length in bytes (IPv6 header excluded).
    pub len: U<16>,
    pub hop: U<8>,
}
