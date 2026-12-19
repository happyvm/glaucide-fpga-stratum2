#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path="support/native_rx_adapters.rs"]
mod adapters;
use adapters::Eth as EthRx;
// Word FIFO(8bytes) + Unpack32(4bytes) + byte FIFO(2bytes).
const TEST_OUTPUT_ELASTIC_BYTES:usize=14;
include!("support/eth_rx_cases.rs");
