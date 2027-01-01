#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
work=$(realpath "$1")
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test top_split32 --test tx_arb --test control32 --test ntp_routing32 >"$work/tests.jsonl"
python3 -u - "$work" <<'PY'
from tools.cosim import replay
import csv
import sys
from pathlib import Path
root=Path(sys.argv[1])
replay.CACHE_DIR=root/'cache'
selected={'server_cmac_latency_at_mii_100mbit',
          'server_t3_error_during_mixed_icmp_burst_at_mii_100mbit',
          'split_mii_admission_keeps_wire_rate_and_t3_for_alternating_families'}
tests=[x for x in replay.inventory(root/'tests.jsonl') if x[0]!='top_split32' or x[1] in selected]
assert len(tests)==21
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(('suite','test','result','benches'))
failed=[]
for case in sorted(tests,key=lambda x:x[0]=='top_split32'):
    row=replay.run_case(case,root/'cosim','fst2tb',600,False)
    writer.writerow(row[:4])
    if row[2]!='PASS' or row[3]<1: failed.append(row)
assert not failed,failed
PY
