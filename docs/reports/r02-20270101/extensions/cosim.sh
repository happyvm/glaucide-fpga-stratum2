#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../../.."
work=$(realpath "$1")
export TMPDIR="$work" PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json \
    --test ntp_client --test ntp_server_native32 --test top_native32 --test top_split32 >"$work/tests.jsonl"
python3 -u - "$work" <<'PY'
from tools.cosim import replay
from concurrent.futures import ThreadPoolExecutor
import csv
import sys
from pathlib import Path
root=Path(sys.argv[1])
replay.CACHE_DIR=root/'cache'
tests=sorted(x for x in replay.inventory(root/'tests.jsonl') if
             x[1].split('::')[-1].startswith(('rfc7821_', 'rfc7822_',
             'rfc9748_s4_3_', 'rfc9769_s2_upstream_interleaved_cmac_',
             'rfc8573_s3_upstream_keeps_poll_open_after_signed_malformed_extensions',
             'rfc8573_s3_upstream_authenticates_the_complete_extension_chain',
             'rfc8573_s3_mtu_extended_request_and_short_requests_coexist_on_mii')))
assert len(tests)==27 and sum('rfc7821_s3_4_' in t[1] for t in tests)==3,tests
writer=csv.writer(sys.stdout,lineterminator='\n')
writer.writerow(('suite','test','result','benches'))
failed=[]
def run(case):
    return replay.run_case(case,root/'cosim','fst2tb',900,False)
with ThreadPoolExecutor(4) as pool:
    for row in pool.map(run,tests):
        writer.writerow(row[:4])
        if row[2]!='PASS' or row[3]<1: failed.append(row)
assert not failed,failed
PY
