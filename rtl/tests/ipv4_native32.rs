#[path="support/native_tx_adapters.rs"]
mod tx_adapters;
use tx_adapters::Ip4 as Ipv4Tx;
#[path="support/native_rx_adapters.rs"]
mod adapters;
use adapters::V4 as Ipv4Rx;
include!("support/ipv4_cases.rs");
