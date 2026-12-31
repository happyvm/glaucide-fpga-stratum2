#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "$here/../../.."
export FORMAL_GENERATOR
FORMAL_GENERATOR=$(realpath "${1:?expected formal_gen}")
out=$(realpath -m "${2:?expected fresh work directory}")
mkdir "$out"
export FORMAL_ARBITRARY_QUOTA=1 FORMAL_WORK_DIR="$out/proof"
bash tools/formal/prove.sh ntp_server prove 3 > "$out/prove.log" 2>&1
grep -q 'DONE (PASS, rc=0)' "$out/prove.log"
echo "ntp_server prove PASS"
"$FORMAL_GENERATOR" ntp_server > "$out/zero.v"
iverilog -g2012 -s plain -o "$out/sim" "$out/zero.v" "$here/plain.sv"
vvp "$out/sim" | tee "$out/zero.log"
grep -q '^PASS normal, RATE and silent from zero$' "$out/zero.log"
