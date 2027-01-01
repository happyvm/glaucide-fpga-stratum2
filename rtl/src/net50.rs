//! Clock-selected instantiations of the shared implementations.
pub const CLOCK_PERIOD_PS: u64 = 20000;
pub mod comp {
    pub use txhdl::comp::*;
    pub type DefaultClock = crate::clocks::ClkNet50;
    pub type Reg<T, C = DefaultClock> = txhdl::comp::Reg<T, C>;
    pub type Regs<T, const N: usize, C = DefaultClock> = txhdl::comp::Regs<T, N, C>;
    pub type Mem<T, const N: usize, C = DefaultClock> = txhdl::comp::Mem<T, N, C>;
    pub type In<T, C = DefaultClock> = txhdl::comp::In<T, C>;
    pub type Out<T, C = DefaultClock> = txhdl::comp::Out<T, C>;
    pub type Rx<T, C = DefaultClock> = txhdl::comp::Rx<T, C>;
    pub type Tx<T, C = DefaultClock> = txhdl::comp::Tx<T, C>;
}
pub use crate::clock;
pub use crate::crc32;
pub use crate::crc32_parallel;
pub use crate::eth_rx;
pub use crate::eth_tx;
pub use crate::ipv4_rx;
pub use crate::ipv4_tx;
pub use crate::ipv6_rx;
pub use crate::ipv6_tx;
pub use crate::ntp_server;
pub use crate::ntp_types;
pub use crate::refid;
pub use crate::root_distance;
pub use crate::stream;
pub use crate::stream32;
pub use crate::top_client;
pub use crate::udp4_tx;
pub use crate::udp6_rx;
pub use crate::udp6_tx;
#[path = "arp.rs"]
pub mod arp;
#[path = "arp32.rs"]
pub mod arp32;
#[path = "clocked_helpers.rs"]
pub mod clocked_helpers;
#[path = "config_clocked.rs"]
pub mod config_clocked;
#[path = "control32.rs"]
pub mod control32;
#[path = "csum.rs"]
pub mod csum;
#[path = "csum32.rs"]
pub mod csum32;
#[path = "entropy.rs"]
pub mod entropy;
#[path = "eth_rx32.rs"]
pub mod eth_rx32;
#[path = "eth_tx32.rs"]
pub mod eth_tx32;
#[path = "fcs32.rs"]
pub mod fcs32;
#[path = "icmp4_unreachable32.rs"]
pub mod icmp4_unreachable32;
#[path = "icmp_echo32.rs"]
pub mod icmp_echo32;
#[path = "ntp_icmp.rs"]
pub mod ntp_icmp;
#[path = "icmpv6.rs"]
pub mod icmpv6;
#[path = "icmpv6_32.rs"]
pub mod icmpv6_32;
#[path = "ip_arb32.rs"]
pub mod ip_arb32;
#[path = "ip_rx32.rs"]
pub mod ip_rx32;
#[path = "icmp6_unreachable32.rs"]
pub mod icmp6_unreachable32;
#[path = "ipv4_tx32.rs"]
pub mod ipv4_tx32;
#[path = "ipv6_tx32.rs"]
pub mod ipv6_tx32;
#[path = "nbr_cache.rs"]
pub mod nbr_cache;
#[path = "ntp_client32.rs"]
pub mod ntp_client32;
#[path = "ntp_demux32.rs"]
pub mod ntp_demux32;
#[path = "ntp_reply_route32.rs"]
pub mod ntp_reply_route32;
#[path = "ntp_server32.rs"]
pub mod ntp_server32;
#[path = "prefix32.rs"]
pub mod prefix32;
#[path = "rx_layers32.rs"]
pub mod rx_layers32;
#[path = "tx_arb32.rs"]
pub mod tx_arb32;
#[path = "udp_meta32.rs"]
pub mod udp_meta32;
#[path = "udp4_tx32.rs"]
pub mod udp4_tx32;
#[path = "udp6_tx32.rs"]
pub mod udp6_tx32;
#[path = "udp_arb32.rs"]
pub mod udp_arb32;
#[path = "udp_rx32.rs"]
pub mod udp_rx32;
#[path = "tx_schedule.rs"]
pub mod tx_schedule;
pub mod config {
    pub use super::config_clocked::Config;
    pub use crate::config::*;
}
