#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/word_io.rs"]
mod word_io;
use ntp_fpga::top::ArtyBoardNative32 as BoardUnderTest;
type CoreW<R, T, C, K> = ntp_fpga::top_native32::ArtyCoreClientNative32<R, T, C, K>;
const CLIENT_TX_LATENCY_V4: u64 = ntp_fpga::top_native32::CLIENT_TX_LATENCY_V4;
const CLIENT_TX_LATENCY_V6: u64 = ntp_fpga::top_native32::CLIENT_TX_LATENCY_V6;
include!("support/top_client_cases.rs");
include!("support/client_recovery_cases.rs");
type GigaCoreW<C, K> = CoreW<GigaRx, GigaTx, C, K>;
const SERVER_XLEAVE: bool = false;
const ICMP4_ERRORS: bool = false;
include!("support/native_gigabit_cases.rs");

#[test]
fn gigabit_single_clock_sustains_consecutive_large_echo_recovery_cases() {
    giga_echo_burst(&giga_echo_cases());
}
