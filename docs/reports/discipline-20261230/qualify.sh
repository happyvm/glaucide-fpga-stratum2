#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run the three benches on a generated, tagged split-clock profile.
set -euo pipefail
top=$(realpath "${1:?expected a split-clock arty_top.v}")
work=$(realpath -m "${2:?expected scratch directory}")
d=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$work"
export PYTHONDONTWRITEBYTECODE=1
for bench in loss servo leap; do
    args=()
    if [[ $bench == leap ]]; then args=("$work/leap"); fi
    python3 "$d/$bench/replay.py" "$top" "${args[@]}" | diff -u "$d/$bench/after.csv" -
    if [[ $bench == loss ]]; then
        python3 "$d/loss/producer.py" "$top" | diff -u "$d/loss/producer.csv" -
    fi
    python3 "$d/$bench/mutate.py" "$top" | diff -u "$d/$bench/mutations.txt" -
    echo "$bench PASS"
done
bash "$d/proof/tagged.sh" "$top" "$work/tagged"
python3 "$d/proof/notice.py" "$top" "$work/notice"
python3 "$d/proof/loss.py" "$top"
python3 "$d/leap/startup.py" "$top" "$work/startup" | diff -u "$d/leap/startup.csv" -
flags=()
expected="$d/leap/withdraw.csv"
if grep -Fq 'reg [4:0] tx_guard' "$top"; then
    flags=(-DTX_GUARD)
    expected="$d/../tx-guard-20261230/late/withdraw.csv"
fi
iverilog -g2012 "${flags[@]}" -s withdrawal -o "$work/withdraw" "$top" "$d/leap/withdraw.sv"
vvp "$work/withdraw" | sed '/\$finish called/d' | diff -u "$expected" -
