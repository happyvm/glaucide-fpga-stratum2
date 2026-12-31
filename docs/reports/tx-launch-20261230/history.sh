#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Invoke from repository root with a fresh work directory.
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected compact split top}")
full=$(realpath "${2:?expected full split top}")
work=$(realpath -m "${3:?expected fresh work directory}")
export PYTHONDONTWRITEBYTECODE=1
python3 "$d/prepare.py" "$work"
export PYTHONPATH="$work:$PWD${PYTHONPATH:+:$PYTHONPATH}"
r="$work/docs/reports/xleave-20261230"
# Connect the separate PHY reset even on the pre-migration drivers.
sed -i "s/\*ordinary_flags(top),/'-DGLAUCIDE_SEPARATE_PHY_RESET', *ordinary_flags(top),/" "$r"/{replay,reset}.py
sed -i 's/\*replay.servo_startup_flags(top),/"-DGLAUCIDE_SEPARATE_PHY_RESET", *replay.ordinary_flags(top),/' "$r/age.py"
(
    python3 "$r/replay.py" "$top" "$work/compact" > "$work/compact.csv" 2> "$work/compact.log"
) &
a=$!
(
    python3 "$r/replay.py" "$full" "$work/full" --phase 5 > "$work/full.csv" 2> "$work/full.log"
    python3 "$r/mixed.py" "$top" "$work/mixed" > "$work/mixed.csv" 2> "$work/mixed.log"
) &
b=$!
(
    python3 "$r/age.py" "$top" "$work/age" > "$work/age.csv" 2> "$work/age.log"
    python3 "$r/reset.py" "$top" "$work/reset" > "$work/reset.csv" 2> "$work/reset.log"
) &
c=$!
status=0
for job in "$a" "$b" "$c"; do
    wait "$job" || status=1
done
if ((status != 0)); then exit "$status"; fi
python3 "$d/history.py" "$work" | diff -u "$d/history.csv" -
