#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the requested BoardFrance top to both independent oracles.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
top=$(realpath "${1:?expected a generated BoardFrance arty_top.v}")
work=$(mktemp -d)
trap 'rm -f -- "$work"/{sim,events,discipline,retain,summary}; rmdir "$work"' EXIT
iverilog -g2012 -s discipline_tb -o "$work/sim" "$top" "$here/discipline_tb.sv"
vvp "$work/sim" > "$work/events"
sed '/\$finish called/d' "$work/events" > "$work/discipline"
diff -u "$here/discipline.csv" "$work/discipline"
echo 'PASS discipline and recovery'
if vvp "$work/sim" +retain > "$work/retain" 2>&1; then
    echo 'Expected the stale history control to fail' >&2
    exit 1
fi
grep -qF 'stale PeerStat after release at input 39 slot 1' "$work/retain"
echo "PASS stale history detected at input 39 slot 1"
python3 -B "$here/selection.py" "$top" > "$work/summary"
diff -u "$here/scenarios.csv" "$work/summary"
