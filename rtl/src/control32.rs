// SPDX-License-Identifier: Apache-2.0
//! Native 32-bit network control branches.
pub use super::arp32::ArpWord32 as ArpControl32;
pub use super::icmp_echo32::IcmpEcho32 as Icmp4Control32;
pub use super::icmpv6_32::Icmpv6Word32 as Icmp6Control32;
