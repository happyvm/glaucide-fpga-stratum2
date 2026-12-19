// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::network_transport32::RxTransport32 as RxPath;
const RX_ELASTIC_BYTES: usize = 40;
include!("support/rx_path_cases.rs");
