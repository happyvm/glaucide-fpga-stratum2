#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test sync_state --test ntp_routing32 --test fcs32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("sync_state", "calendar_finds_next_midnight_through_last_second_of_2136_unfolding"),
    ("sync_state", "rfc_sync_matrix::calendar_crosses_midnight_without_a_new_vote"),
    ("ntp_routing32", "reservation_expires_even_if_no_payload_follows"),
    ("ntp_routing32", "reply_route_keeps_the_address_ports_and_latency_of_each_family_during_stalls"),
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
