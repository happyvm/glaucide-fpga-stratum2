#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::ipv6_tx::Ipv6Tx;
use ntp_fpga::ipv6_rx::Ipv6Rx;
include!("support/ipv6_cases.rs");
