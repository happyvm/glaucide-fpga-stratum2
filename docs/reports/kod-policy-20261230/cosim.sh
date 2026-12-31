#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test ntp_client --test security_client \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("security_client", "informational_kisses_with_right_origin_leave_the_poll_open"),
    ("ntp_client", "passive_kisses_leave_the_poll_open_until_a_reply_or_the_original_deadline"),
    ("ntp_client", "passive_kisses_leave_interleaved_polls_and_misses_unchanged"),
    ("ntp_client", "shared_rate_rotates_all_four_associations_across_era_and_confirmation_delay"),
    ("ntp_client", "shared_rate_covers_signed_and_mixed_peers_but_rejects_bad_tags"),
    ("ntp_client", "shared_rate_counts_distinct_pending_polls_once_and_saturates"),
    ("ntp_client", "shared_rate_fixed_port_matches_the_only_remaining_poll_after_rotation"),
    ("ntp_client", "shared_rate_stops_pending_resolution_then_yields_after_last_failure"),
    ("ntp_client", "shared_rate_lost_confirmation_and_step_preserve_spacing"),
    ("ntp_client", "shared_rate_keeps_two_servers_independent_across_a_partial_disable"),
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
