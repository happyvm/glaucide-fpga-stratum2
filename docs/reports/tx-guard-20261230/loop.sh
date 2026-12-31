#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
top=$(realpath "${1:?expected generated arty_top.v}")
work=$(realpath -m "${2:?expected scratch directory}")
here=$(dirname "$(realpath "$0")")
d="$here/../discipline-20261230/leap"
mkdir -p "$work"
iverilog -g2012 -DTX_GUARD -s withdrawal -o "$work/withdraw" "$top" "$d/withdraw.sv"
vvp "$work/withdraw" | sed '/\$finish called/d' > "$work/withdraw.csv"
diff -u "$here/late/withdraw.csv" "$work/withdraw.csv"
for job in replay startup; do
    expected=after
    if [[ $job == startup ]]; then expected=startup; fi
    python3 "$d/$job.py" "$top" "$work/$job" > "$work/$job.csv"
    diff -u "$d/$expected.csv" "$work/$job.csv"
done
python3 "$d/mutate.py" "$top" | diff -u "$d/mutations.txt" -
