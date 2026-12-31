#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test clock_filter --test ntp_client --test servo \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("clock_filter", "queued_misses_cannot_age_a_different_generation"),
    ("ntp_client", "stalled_miss_retains_the_generation_of_the_decision"),
    ("servo", "epoch_change_aborts_the_servo_at_every_busy_cycle"),
    ("servo", "acquisition_waits_for_a_correction_in_the_new_generation"),
    ("servo", "leap_on_fin2_never_publishes_the_provisional_trim"),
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
