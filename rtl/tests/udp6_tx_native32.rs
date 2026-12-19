#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/native_rx_adapters.rs"]
mod rx_adapters;
#[path="support/native_tx_adapters.rs"]
mod tx_adapters;
use tx_adapters::Udp6 as Udp6Tx;
const TX_REQ_LATENCY:usize=8;
const TX_FIRST_LATENCY:usize=11;
include!("support/udp6_cases.rs");
