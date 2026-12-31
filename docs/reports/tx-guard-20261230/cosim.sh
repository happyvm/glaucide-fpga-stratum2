#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test sync_state --test ntp_server_native32 --test split_clock \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("sync_state", "rfc_sync_matrix::calendar_crosses_midnight_without_a_new_vote"),
    ("sync_state", "leap_deadline_requires_a_live_armed_vote_on_the_first_snapshot"),
    ("ntp_server_native32", "one_cycle_month_end_guard_never_seeds_a_reply_even_after_t3"),
    ("split_clock", "status_snapshots_never_mix_epochs"),
    ("split_clock", "clock_step_masks_status_until_the_three_stage_snapshot_catches_up"),
    ("split_clock", "double_step_masks_status_even_when_network_parity_is_unchanged"),
    ("split_clock", "four_steps_mask_status_even_when_both_low_bits_match"),
    ("split_clock", "generation_exhaustion_masks_even_matching_status"),
}
cases = [c for c in replay.inventory(root / 'tests.jsonl') if c[:2] in expected]
if {c[:2] for c in cases} != expected or len(cases) != len(expected):
    raise SystemExit('Incomplete Rust inventory')
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(('suite', 'test', 'result', 'traces'))
for case in cases:
    row = replay.run_case(case, root / 'replay', 'fst2tb', 120, False)
    writer.writerow(row[:4])
    sys.stdout.flush()
    if row[2] != 'PASS' or row[3] < 1:
        raise SystemExit(f'Unexpected replay result {row}')
PY
