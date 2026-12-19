#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::udp6_tx::Udp6Tx;
const TX_REQ_LATENCY:usize=3;
const TX_FIRST_LATENCY:usize=4;
include!("support/udp6_cases.rs");
