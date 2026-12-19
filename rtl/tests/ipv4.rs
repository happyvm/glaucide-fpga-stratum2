#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::ipv4_tx::Ipv4Tx;
use ntp_fpga::ipv4_rx::Ipv4Rx;
include!("support/ipv4_cases.rs");
