// SPDX-License-Identifier: Apache-2.0
//! Common ARP address-cache result and resolution timing.
use txhdl::comp::mux;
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
    /// Delay from the confirmed IPv6 solicitation SFD. Accelerated test profiles
    /// use their short ARP delay unless they explicitly set another value.
    const ND_TIMEOUT: u64 = Self::TIMEOUT;
    /// Cycles between age increments. Independent of the NTP clock.
    const AGE_CYCLES: u64 = 1_000_000_000_000 / super::CLOCK_PERIOD_PS;
}

/// The real board: [`ARP_TIMEOUT_CYCLES`].
#[derive(Default)]
pub struct Board;
impl ArpTiming for Board {
    const TIMEOUT: u64 = ARP_TIMEOUT_CYCLES;
    // Keep 1.34217728 s for both 50 MHz split and 100 MHz native operation.
    const ND_TIMEOUT: u64 = if super::CLOCK_PERIOD_PS == 20000 { 1 << 26 } else { 1 << 27 };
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

/// One tick per second on the network clock. The high bit marks expiry
/// after 128 ticks. Only a fresh write or a flush may clear that bit.
#[txhdl::lower]
pub(crate) fn cache_age(age: U<8>, tick: Bit, clear: Bit) -> U<8> {
    let next = mux(tick & !age.bit(7), age + U::<8>::from(1u8), age);
    mux(clear, U::<8>::from(0u8), next)
}
