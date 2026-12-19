#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::eth_tx::EthTx;
include!("support/eth_tx_cases.rs");
