#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Rerun the earlier CDC proof at the output of the full selector.
set -euo pipefail
d=$(dirname "$(realpath "$0")")
prev="$d/../../tx-deadline-20261230"
work=$(realpath -m "${4:?expected scratch directory}")
mkdir -p "$work"
python3 -B "$prev/read/run.py" "$1" "$work/read" --same "$2" --same "$3" >"$work/read.txt"
python3 -B "$prev/cadence/check.py" "$1" "$work/lag" | diff -u "$prev/cadence/results.txt" -
python3 -B "$prev/cross/replay.py" "$1" "$work/return" --same "$2" --same "$3" --decision missed
