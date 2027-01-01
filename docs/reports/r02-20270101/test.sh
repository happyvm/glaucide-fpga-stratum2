#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
report=$(realpath "$1")
test_all() {
    cargo test --release --offline --locked -p ntp_fpga -j 7 --no-fail-fast "$@"
}
test_all --test nd_client --test security_client --test ntp_client --test control32 -- --test-threads=3 >"$report/nd.log" 2>&1
test_all --test client_sync --test clock_filter --test csum --test ipv4_native32 \
  --test ntp_client --test ntp_server --test ntp_server_native32 --test selection \
  --test servo --test sync_state --test top_native32 --test top_split32 \
  -- rfc --test-threads=3 >"$report/rfc.log" 2>&1
test_all -- --include-ignored --test-threads=4 >"$report/all.log" 2>&1
