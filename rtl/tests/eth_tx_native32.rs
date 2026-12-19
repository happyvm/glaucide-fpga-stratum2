#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path="support/native_tx_adapters.rs"]
mod adapters;
use adapters::Eth as EthTx;
include!("support/eth_tx_cases.rs");
