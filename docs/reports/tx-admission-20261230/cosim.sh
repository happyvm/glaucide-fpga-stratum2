#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test ntp_routing32 --test tx_arb --test fcs32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("ntp_routing32", "split_admission_counts_all_grants_and_reopens_after_the_terminal_word"),
    ("ntp_routing32", "reservation_expires_even_if_no_payload_follows"),
    ("ntp_routing32", "reply_route_keeps_the_address_ports_and_latency_of_each_family_during_stalls"),
    ("tx_arb", "downstream_backpressure"),
    ("tx_arb", "all_ready_round_robin"),
    ("tx_arb", "payload_gaps_and_late_payload"),
    ("fcs32", "append_all_lengths_padding_tail_masks_and_independent_crc"),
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
