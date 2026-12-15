// SPDX-License-Identifier: Apache-2.0
type TransportUnderTest<S, C> = ntp_fpga::tx_path::TxPathG<12, 4096, 13, S, C>;
const WIDE_TRANSPORT: bool = false;
include!("support/tx_path_cases.rs");
