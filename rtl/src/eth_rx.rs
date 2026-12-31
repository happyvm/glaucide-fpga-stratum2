// SPDX-License-Identifier: Apache-2.0
//! Ethernet receive metadata and EtherTypes.
use txhdl::types::{Bit, U};
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// EtherType of ARP.
pub const ET_ARP: u16 = 0x0806;
/// EtherType of IPv4.
pub const ET_IPV4: u16 = 0x0800;
/// EtherType of IPv6.
pub const ET_IPV6: u16 = 0x86DD;

/// Header of an accepted frame, one per frame, before its first payload byte.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct EthMeta {
    /// Destination MAC, first wire byte in the most significant byte.
    pub dst: U<48>,
    /// Source MAC, same layout.
    pub src: U<48>,
    pub ethertype: U<16>,
    /// Group bit of the destination (multicast or broadcast).
    pub multicast: Bit,
    /// Receive timestamp of the frame (NTP 32.32), popped from `stamps`.
    pub ts: U<64>,
    /// Clock generation captured with this timestamp at RX SFD.
    pub rx_epoch: U<16>,
}
