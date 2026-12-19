// SPDX-License-Identifier: Apache-2.0
//! UDP/IPv4 transmit request metadata.
use txhdl::types::U;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

pub const MAX_PAYLOAD: usize = 128;
/// IP protocol number of UDP.
pub const PROTO_UDP: u8 = 17;

/// One datagram to send, supplied once per datagram, before its payload.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct UdpTxReq {
    /// Ethernet destination; first wire byte in the most significant byte.
    pub dst_mac: U<48>,
    /// Destination IPv4 address, first wire byte most significant.
    pub dst_ip: U<32>,
    pub sport: U<16>,
    pub dport: U<16>,
    /// Payload length in bytes (UDP header excluded), 1 to 128.
    pub len: U<16>,
}
