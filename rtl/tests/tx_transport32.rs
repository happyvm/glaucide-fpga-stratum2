// SPDX-License-Identifier: Apache-2.0
type TransportUnderTest<S, C> = ntp_fpga::network_transport32::TxTransport32<S, C>;
const WIDE_TRANSPORT: bool = true;
include!("support/tx_path_cases.rs");
