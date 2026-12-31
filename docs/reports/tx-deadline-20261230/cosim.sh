#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test mii_tx --test tx_words32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("mii_tx", "split_mute_preserves_the_reserved_slot_and_following_frame"),
    ("tx_words32", "split_expiry_skips_only_server_replies_across_cookie_wrap"),
    ("tx_words32", "split_cumulative_delay_is_checked_only_at_launch"),
    ("mii_tx", "split_strobe_predicts_only_the_sfd_nibble_and_preserves_the_pins"),
    ("mii_tx", "frames_of_64_and_1518_bytes"),
    ("tx_words32", "split_stamps_remove_only_the_synchronizer_delay_across_wrap"),
    ("tx_words32", "completion_type_and_cookie_follow_only_successful_frames"),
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
