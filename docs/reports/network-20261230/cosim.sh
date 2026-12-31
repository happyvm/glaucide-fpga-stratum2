#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root with a fresh work directory.
set -euo pipefail
work=$(realpath -m "${1:?expected scratch directory}")
mkdir -p "$work"
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2}
cargo test --release --offline --locked -p ntp_fpga --no-run \
    --test mii_rx --test fcs32 --test eth_rx_native32 --test udp_rx32 \
    --test ipv4_native32 --test ipv6_native32 \
    --message-format=json > "$work/tests.jsonl"
python3 - "$work" <<'PY'
import csv
from pathlib import Path
import sys
from tools.cosim import replay

root = Path(sys.argv[1])
replay.CACHE_DIR = root / 'cache'
expected = {
    ("mii_rx", "rx_er_marks_last"),
    ("mii_rx", "odd_nibble_marks_last"),
    ("mii_rx", "too_long_frame_is_cut_at_1518"),
    ("mii_rx", "overrun_then_next_frame"),
    ("fcs32", "check_every_tail_bad_fcs_input_error_runts_and_timestamp_pairing"),
    ("eth_rx_native32", "stamp_follows_its_frame_across_drops"),
    ("ipv4_native32", "rfc1071_ipv4_checksum_includes_every_option_word_under_stalls"),
    ("ipv4_native32", "rx_truncated_and_err"),
    ("ipv6_native32", "rx_dispatches_only_supported_next_headers_without_leaking_metadata"),
    ("ipv6_native32", "rx_truncated_and_err"),
    ("udp_rx32", "checksum_policy_length_errors_and_next_packet_recovery"),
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
