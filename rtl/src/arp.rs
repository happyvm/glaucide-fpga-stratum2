// SPDX-License-Identifier: Apache-2.0
//! Common ARP address-cache result and resolution timing.
use txhdl::types::{Bit, U};
use txhdl::{Transaction as TransactionDerive, Value as ValueDerive};

/// EtherType of ARP.
pub const ET_ARP: u16 = 0x0806;
/// ARP packet length (Ethernet/IPv4).
pub const ARP_LEN: u8 = 28;

/// Answer of a cache lookup.
#[derive(TransactionDerive, ValueDerive, Clone, Copy, Default, Debug)]
pub struct ArpEntry {
    pub found: Bit,
    /// MAC of the entry; 0 when `found` is 0.
    pub mac: U<48>,
}

/// Pending-resolution timeout of the board: 2^26 cycles of `clk_sys`
/// (about 0.67 s at 100 MHz).
pub const ARP_TIMEOUT_CYCLES: u64 = 1 << 26;

/// The timing of the ARP unit, a trait so that tests and the proof use a
/// short timeout (as `phy_init.rs` does with `PhyTiming`).
pub trait ArpTiming: Default {
    /// Cycles a resolution waits for its reply before being abandoned
    /// (at least 2, at most 2^31).
    const TIMEOUT: u64;
}

/// The real board: [`ARP_TIMEOUT_CYCLES`].
#[derive(Default)]
pub struct Board;
impl ArpTiming for Board {
    const TIMEOUT: u64 = ARP_TIMEOUT_CYCLES;
}

/// The testbench: a timeout of a few hundred cycles.
#[derive(Default)]
pub struct Sim;
impl ArpTiming for Sim {
    const TIMEOUT: u64 = 300;
}

/// The proof: a timeout of a few cycles.
#[derive(Default)]
pub struct Formal;
impl ArpTiming for Formal {
    const TIMEOUT: u64 = 4;
}
