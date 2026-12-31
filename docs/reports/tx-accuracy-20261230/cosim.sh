#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test mii_tx --test tx_words32 --test fcs32 --test ntp_server_native32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("ntp_server_native32", "xleave_collision_history_expiry_and_step"),
    ("ntp_server_native32", "policy_hash_wait_bram_read_and_kod_with_both_families"),
    ("ntp_server_native32", "xleave_clock_step_through_word_40_aborts_only_the_last_beat"),
    ("tx_words32", "split_classic_deadline_uses_wire_t3_and_keeps_interleaved_history"),
    ("fcs32", "t3_mode_uses_only_the_discarded_half_of_the_last_fcs_word"),
    ("fcs32", "append_all_lengths_padding_tail_masks_and_independent_crc"),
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
