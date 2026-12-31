#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the project root. Provide a fresh output directory and,
# optionally, the JSON lines from a completed Cargo test --no-run.
set -euo pipefail
export CARGO_NET_OFFLINE=true
out=$(realpath -m "${1:?expected a fresh output directory}")
mkdir "$out"
if [[ $# == 1 ]]; then
    cargo test --release --locked --offline --no-run -p ntp_fpga --test top_split32 \
        --message-format=json >"$out/split.jsonl"
else
    cp "$2" "$out/split.jsonl"
fi
export GLAUCIDE_COSIM_OUTPUT="$out/results"
cases=(
    gigabit_interleaves_arp_ndp_and_echo_with_ntp
    gigabit_matches_ntp_replies_to_each_link_local_global_and_routed_request
    server_answers_while_client_polls
    server_t3_error_with_client_wired
    server_cmac_latency_at_mii_100mbit
    server_t3_error_during_mixed_icmp_burst_at_mii_100mbit
    server_xleave_uses_confirmed_tx_sfd_under_icmp_load
    split_mii_admission_keeps_wire_rate_and_t3_for_alternating_families
)
bash tools/cosim/run.sh --inventory "$out/split.jsonl" --jobs 4 --timeout 1200 \
    "${cases[@]/#/top_split32:}" >"$out/replay.log" 2>&1 || { tail -14 "$out/replay.log" >&2; exit 1; }
python3 - "$out" "${cases[@]}" <<'PY'
import csv
from pathlib import Path
import sys
root = Path(sys.argv[1])
report, = (root/'results').glob('full.*/results.csv')
with report.open(newline='') as stream:
    cases = sorted(csv.DictReader(stream), key=lambda r: r['test'])
if [r['test'] for r in cases] != sorted(sys.argv[2:]):
    raise SystemExit('unexpected test list')
writer = csv.writer(sys.stdout, lineterminator='\n')
writer.writerow(('suite', 'test', 'result', 'benches'))
for row in cases:
    if (row['suite'] != 'top_split32' or row['result'] != 'PASS'
            or row['details'] != 'PASS' or int(row['benches']) < 1):
        raise SystemExit(f"strict replay required for {row['test']}")
    writer.writerow([row[k] for k in ('suite', 'test', 'result', 'benches')])
PY
