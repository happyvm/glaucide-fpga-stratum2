// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/native_transport_adapters.rs"]
mod native_transport_adapters;
use native_transport_adapters::RxTransport32 as RxPath;
const RX_ELASTIC_BYTES: usize = 40;
include!("support/rx_path_cases.rs");
