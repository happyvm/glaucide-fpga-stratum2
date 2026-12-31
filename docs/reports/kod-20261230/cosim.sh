#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test ntp_client --test clock_filter --test client_sync \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("ntp_client", "unknown_x_kod_keeps_the_same_poll_open_and_expires_once"),
    ("ntp_client", "unknown_x_kod_with_valid_cmac_keeps_the_same_poll_open_and_expires_once"),
    ("ntp_client", "unknown_x_kod_preserves_interleaved_measurement_and_retry_cookie"),
    ("ntp_client", "unknown_x_kod_with_valid_cmac_preserves_interleaved_measurement_and_retry_cookie"),
    ("ntp_client", "denial_withdraws_only_the_same_server_across_local_ports"),
    ("ntp_client", "signed_denial_waits_for_a_valid_mac_before_retiring_aliases"),
    ("ntp_client", "fixed_port_denial_includes_an_unarmed_alias_and_clears_on_disable"),
    ("clock_filter", "withdrawal_clears_the_entire_window_and_preserves_an_independent_peer"),
    ("clock_filter", "queued_withdrawal_respects_sample_priority_and_clock_generation"),
    ("client_sync", "withdrawing_the_system_peer_fails_over_then_loses_sync_on_the_last_withdrawal"),
}
cases = [c for c in replay.inventory(root / 'tests.jsonl') if c[:2] in expected]
if {c[:2] for c in cases} != expected or len(cases) != len(expected):
    raise SystemExit('Incomplete Rust inventory')
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(('suite', 'test', 'result', 'traces'))
for case in cases:
    row = replay.run_case(case, root / 'replay', 'fst2tb', 600, False)
    writer.writerow(row[:4])
    sys.stdout.flush()
    if row[2] != 'PASS' or row[3] < 1:
        raise SystemExit(f'Unexpected replay result {row}')
PY
