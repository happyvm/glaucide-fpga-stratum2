// SPDX-License-Identifier: Apache-2.0
#[allow(dead_code, unused_imports, unused_macros)]
#[path = "support/cosim.rs"]
mod cosim;
#[path = "support/native_transport_adapters.rs"]
mod native_transport_adapters;
type TransportUnderTest<S, C> = native_transport_adapters::TxTransport32<S, C>;
const WIDE_TRANSPORT: bool = true;
include!("support/tx_path_cases.rs");
