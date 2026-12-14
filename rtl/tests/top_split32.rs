use ntp_fpga::top::ArtyBoardSplit32 as BoardUnderTest;
type CoreW<R, T, C, K> = ntp_fpga::top_split32::ArtyCoreSplit32<R, T, C, K>;
const CLIENT_TX_LATENCY_V4: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V4;
const CLIENT_TX_LATENCY_V6: u64 = ntp_fpga::top_split32::CLIENT_TX_LATENCY_V6;
include!("support/split_client_cases.rs");
include!("support/native_gigabit_cases.rs");
