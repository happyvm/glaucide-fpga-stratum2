// SPDX-License-Identifier: Apache-2.0
//! Ethernet transmit metadata.
use txhdl::types::U;
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// Minimum frame length before the FCS (64 - 4).
pub const MIN_BODY: usize = 60;

/// Ethernet header fields the layer above supplies, one per frame.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct EthHdr {
    /// Destination MAC; byte 0 on the wire is the most significant byte.
    pub dst: U<48>,
    pub ethertype: U<16>,
}
