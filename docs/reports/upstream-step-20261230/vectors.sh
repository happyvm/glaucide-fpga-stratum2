#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run from the repository root to locate both vector files.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -f "$work"/{clock_filter_tb,selection_tb}; rmdir "$work"' EXIT
rtl=${1:?expected generated arty_top.v}
for tb in clock_filter_tb selection_tb; do
    iverilog -g2012 -s "$tb" -o "$work/$tb" "$rtl" "rtl/hdl/tests/$tb.sv"
    vvp "$work/$tb"
done
