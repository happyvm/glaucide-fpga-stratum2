#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run in a new directory. No board, socket or hardware tools required.
set -euo pipefail
d=$(cd "$(dirname "$0")" && pwd)
work=${1:?supply a work directory}
python=${PYTHON:-python3}
export PYTHONDONTWRITEBYTECODE=1
unset GLAUCIDE_COSIM_DIR
"$python" -c 'import hypothesis; assert hypothesis.__version__ == "6.179.0"'
command -v iverilog >/dev/null
command -v vvp >/dev/null
if [[ ${2:-} != --recheck ]]; then
    "$python" "$d/campaign.py" "$work" -j "${JOBS:-4}"
fi
for key in B G1 G2; do
    "$python" "$d/profiles.py" "$work/$key" > "$work/$key/profile.log"
done
printf '%s\n' B M{01..48} S01 S02 S03 S11 |
    xargs -P "${JOBS:-4}" -n 1 bash -c '"$1" "$2/calendar_check.py" "$3/$4" > "$3/$4/calendar.log"' _ "$python" "$d" "$work"
for key in B S10 S11; do
    "$python" "$d/edges.py" "$work/$key" > "$work/$key/edges.log"
done
"$work/B/generator" "$work/fr" --with-client --native32 --split-clocks --fr-upstream
iverilog -g2012 -s midnight -o "$work/midnight" "$work/fr/arty_top.v" "$d/midnight.sv"
vvp "$work/midnight" > "$work/midnight.log"
"$python" "$d/results.py" "$work"
diff -u "$d/results.csv" "$work/results.csv"
diff -u "$d/traces.txt" "$work/traces.txt"
