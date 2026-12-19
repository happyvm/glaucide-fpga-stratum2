#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::eth_rx::EthRx;
const TEST_OUTPUT_ELASTIC_BYTES:usize=0;
include!("support/eth_rx_cases.rs");
