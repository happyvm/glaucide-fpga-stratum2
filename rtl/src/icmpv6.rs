// SPDX-License-Identifier: Apache-2.0
//! Neighbor Discovery learning metadata shared by the cache and native ICMPv6.
use txhdl::types::{Bit, U};
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct NdLearn {
    pub ip: U<128>,
    pub mac: U<48>,
    /// An unsolicited advertisement completes an INCOMPLETE entry as STALE.
    pub stale: Bit,
    pub router: Bit,
    /// Refresh only. The cache may not allocate or revive a mapping.
    pub update: Bit,
    /// NS reports a source address without asserting a router role.
    pub from_ns: Bit,
    pub override_mac: Bit,
    pub has_mac: Bit,
}

/// A cached host may still be addressed directly after it stops routing.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct NdEntry {
    pub found: Bit,
    pub mac: U<48>,
    pub router: Bit,
}
