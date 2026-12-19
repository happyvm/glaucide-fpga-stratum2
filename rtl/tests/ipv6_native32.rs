#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path="support/native_tx_adapters.rs"]
mod tx_adapters;
use tx_adapters::Ip6 as Ipv6Tx;
#[path="support/native_rx_adapters.rs"]
mod rx_adapters;
use rx_adapters::V6 as Ipv6Rx;
include!("support/ipv6_cases.rs");
