#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from repository root with a fresh directory.
set -euo pipefail
work=$(realpath -m "${1:?expected a new directory}")
mkdir "$work"
export GLAUCIDE_COSIM_OUTPUT="$work/out"
export COSIM_TOOL_TARGET_DIR="${COSIM_TOOL_TARGET_DIR:-$work/fst}"
cargo test --release --offline --locked -p ntp_fpga --no-run --test crc32 --test stream \
  --message-format=json > "$work/idle.jsonl"
run=(bash tools/cosim/run.sh --inventory "$work/idle.jsonl" --jobs 2 --timeout 600)
"${run[@]}" > "$work/first.log"
reports=("$work"/out/full.*/results.csv)
test "${#reports[@]}" -eq 1
python3 - "${reports[0]}" <<'PY'
import csv
from pathlib import Path
import sys
with Path(sys.argv[1]).open(newline='') as stream:
    rows = list(csv.DictReader(stream))
out = csv.writer(sys.stdout, lineterminator='\n')
out.writerow(('suite', 'test', 'result', 'benches'))
for r in sorted(rows, key=lambda x: (x['suite'], x['test'])):
    out.writerow([r[k] for k in ('suite', 'test', 'result', 'benches')])
PY
"${run[@]}" --previous "${reports[0]}" > "$work/resume.log"
grep -qx 'All 9 selected cases already covered' "$work/resume.log"
