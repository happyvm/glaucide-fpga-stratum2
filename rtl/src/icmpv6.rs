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
}
