// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
use ntp_fpga::rx_path::RxPath;
const RX_ELASTIC_BYTES: usize = 8;
include!("support/rx_path_cases.rs");
