#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::udp4_tx::Udp4Tx;
const TX_REQ_LATENCY:usize=3;
const TX_FIRST_LATENCY:usize=4;
include!("support/udp4_cases.rs");
