#[path="support/native_tx_adapters.rs"]
mod adapters;
use adapters::Eth as EthTx;
include!("support/eth_tx_cases.rs");
