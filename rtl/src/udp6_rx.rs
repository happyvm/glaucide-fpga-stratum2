// SPDX-License-Identifier: Apache-2.0
//! IPv6 checksum helper shared by the native UDP transmitter.
use crate::csum::sum8;
use txhdl::types::U;
use txhdl::lower;

pub const NTP_PORT: u16 = 123;
/// Next header value of UDP.
pub const PROTO_UDP: u8 = 17;

/// Sums the eight 16-bit words of a 128-bit address into `acc`: `acc` plus
/// the balanced tree [`sum8`] (4 additions deep instead of a chain of 8,
/// task T5.3; same integer, no partial sum wraps). Shared with `udp6_tx`.
#[lower]
pub fn words8_into(acc: U<32>, x: U<128>) -> U<32> {
    acc + sum8(x)
}
