#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root. Supply an empty scratch directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test ntp_client --test clock_filter --test selection --test servo --test client_sync --test sync_state \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
from pathlib import Path
import sys
from tools.cosim import replay
w = Path(sys.argv[1])
replay.CACHE_DIR = w / "cache"
prefixes = ("client_generation_", "generation_", "upstream_generations_", "each_clock_step_requires_", "retained_best_")
cases = [c for c in replay.inventory(w / "tests.jsonl") if c[1].startswith(prefixes)]
assert len(cases) == 17, cases
total = 0
for case in cases:
    row = replay.run_case(case, w / "replay", "fst2tb", 120, False)
    print(row, flush=True)
    assert row[2] == "PASS"
    total += row[3]
print(total)
PY
