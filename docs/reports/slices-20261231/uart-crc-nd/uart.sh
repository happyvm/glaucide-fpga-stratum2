#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare against the same source revision as the previous serializer trial.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$(realpath "${1:?trial}")
hdl="$work/project/rtl/hdl"
candidate="$hdl/arty_debug_uart.v"
git show 5af99c3:rtl/hdl/arty_debug_uart.v | sed 's/^module arty_debug_uart /module arty_debug_uart_ref /' >"$work/ref.v"
bash "$here/counters.sh" "$work" >"$work/serial-proof.log" 2>&1
grep 'DONE (PASS' "$work/serial-proof.log"
for test in arty_debug_uart_tb.v tests/arty_debug_uart_tb.v; do
    iverilog -g2012 -s arty_debug_uart_tb -o "$work/framing" "$candidate" "$hdl/$test"
    vvp "$work/framing"
done
python3 -m unittest discover -s "$work/project/tools/ntpperf" -p 'test_uart*.py'
src=("$work/ref.v" "$candidate")
iverilog -g2012 -s rollover -o "$work/roll" "${src[@]}" "$here/rollover.sv"
vvp "$work/roll" >"$work/roll.log"
grep '^PASS rollover' "$work/roll.log"
src+=("$here/../uart/compare.sv")
while read -r e s period interrupt; do
    iverilog -g2012 -s compare -Pcompare.E="$e" -Pcompare.S="$s" \
        -Pcompare.HZ=300000 -Pcompare.BAUD=100000 -Pcompare.PERIOD="$period" \
        -Pcompare.INTERRUPT="$interrupt" -o "$work/check" "${src[@]}"
    vvp "$work/check"
done <<'CASES' > "$work/cycles.log"
16 1 1500 107
32 27 17000 8401
32 45 30000 21595
32 45 21608 139
32 45 1 713
2 1 1 109
1 2 962 960
1 1 2 1
CASES
verilator --binary --timing -j 2 --top-module compare --Mdir "$work/obj" \
    -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND -Wno-TIMESCALEMOD "${src[@]}" > "$work/build.log"
"$work/obj/Vcompare" >> "$work/cycles.log"
grep '^PASS' "$work/cycles.log" | diff -u "$here/../uart/cycles.txt" -
