#[path="support/native_tx_adapters.rs"]
mod adapters;
use adapters::Udp4 as Udp4Tx;
const TX_REQ_LATENCY:usize=8;
const TX_FIRST_LATENCY:usize=11;
include!("support/udp4_cases.rs");
