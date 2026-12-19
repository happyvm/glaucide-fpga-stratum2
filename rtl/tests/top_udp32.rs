// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::network_transport32::WordUdpNetwork32 as TransportMode;
use ntp_fpga::top::ArtyBoardWithClientUdp32 as BoardUnderTest;
type CoreW<R,T,C,K> = ntp_fpga::top_client::ArtyCoreClient<R,T,C,K,TransportMode>;
const CLIENT_TX_LATENCY_V4: u64 = ntp_fpga::top_client::CLIENT_TX_LATENCY_V4
    + <TransportMode as ntp_fpga::network_transport32::NetworkMode<ClkRx, ClkTx>>::TX_ADJ;
const CLIENT_TX_LATENCY_V6: u64 = ntp_fpga::top_client::CLIENT_TX_LATENCY_V6
    + <TransportMode as ntp_fpga::network_transport32::NetworkMode<ClkRx, ClkTx>>::TX_ADJ;
include!("support/top_client_cases.rs");
