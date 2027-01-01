#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare complete local MII transcripts and the four FIFO counters.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
base=$(realpath "${1:?expected shared-accumulator run}")
work=$(realpath "${2:?expected a prepared directory}")
shift 2
if (( !$# )); then set -- distributed block; fi
mkdir "$work/mix"
for name in gold "$@"; do
    top="$work/$name/input/arty_top.v"
    if [[ $name == gold ]]; then top="$base/after/arty_top.v"; fi
    python3 "$here/../channels.py" "$top" "$work/mix/$name" >"$work/mix/$name.log" 2>&1 &
    pids+=("$!")
done
for pid in "${pids[@]}"; do wait "$pid"; done
cd "$work/mix"
for name in "$@"; do
    cmp gold/channels.csv "$name/channels.csv"
    for phase in 8 21; do
        for test in spaced short mtu queue burst; do
            cmp "gold/$phase/$test.log" "$name/$phase/$test.log"
        done
    done
done
wc -l gold/{8,21}/{spaced,short,mtu,queue,burst}.log
