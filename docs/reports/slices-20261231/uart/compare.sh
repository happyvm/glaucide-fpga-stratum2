#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root, against the archived trial or a supplied file.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
file=rtl/hdl/arty_debug_uart.v
git show "5af99c3:$file" > "$work/original.v"
sed 's/^module arty_debug_uart /module arty_debug_uart_ref /' "$work/original.v" > "$work/ref.v"
candidate=${1:-$work/indexed.v}
if [[ $# -eq 0 ]]; then
    patch -s -o "$candidate" "$work/original.v" "$here/indexed.patch"
fi
if cmp -s "$work/original.v" "$candidate"; then echo "Missing distinct candidate" >&2; exit 1; fi
python3 "$here/payload.py" "$candidate"
sources=("$work/ref.v" "$candidate" "$here/compare.sv")
# Accelerate transmission and deadlines for four-state tests.
while read -r e s period interrupt; do
    iverilog -g2012 -s compare -Pcompare.E="$e" -Pcompare.S="$s" \
        -Pcompare.HZ=300000 -Pcompare.BAUD=100000 -Pcompare.PERIOD="$period" \
        -Pcompare.INTERRUPT="$interrupt" -o "$work/check" "${sources[@]}"
    vvp "$work/check"
done <<'CASES'
16 1 1500 107
32 27 17000 8401
32 45 30000 21595
32 45 21608 139
32 45 1 713
2 1 1 109
1 2 962 960
1 1 2 1
CASES
# The unaccelerated SFD profile includes the full one-second sampling period.
verilator --binary --timing -j 2 --top-module compare --Mdir "$work/obj" \
    -Wno-WIDTHTRUNC -Wno-WIDTHEXPAND -Wno-TIMESCALEMOD "${sources[@]}" > "$work/build.log" ||
    { tail -30 "$work/build.log" >&2; exit 1; }
"$work/obj/Vcompare"
