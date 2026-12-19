// SPDX-License-Identifier: Apache-2.0
//! IPv4 transmit request metadata.
use txhdl::types::U;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// EtherType of IPv4.
pub const ET_IPV4: u16 = 0x0800;
/// Time to live of every packet we send.
pub const TTL: u8 = 64;

/// One packet to build, supplied once per packet.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct IpTxReq {
    /// Ethernet destination; first wire byte in the most significant byte.
    pub dst_mac: U<48>,
    pub dst_ip: U<32>,
    pub proto: U<8>,
    /// Payload length in bytes (IPv4 header excluded).
    pub len: U<16>,
}
