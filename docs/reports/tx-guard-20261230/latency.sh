#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --test top_split32 -- \
    --exact --test-threads=1 --nocapture \
    client_t1_uses_confirmed_sfd_during_icmp_bursts \
    server_cmac_latency_at_mii_100mbit \
    server_t3_error_during_mixed_icmp_burst_at_mii_100mbit \
    server_xleave_uses_confirmed_tx_sfd_under_icmp_load
