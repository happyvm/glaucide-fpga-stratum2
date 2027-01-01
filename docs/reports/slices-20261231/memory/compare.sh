#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
dir=$(realpath "${1:?expected a trial directory}")
kind=${2:?expected distributed, block or banks}
libs="${XILINX_VIVADO:?Vivado installation}/data/verilog/src/unisims"
gold="$dir/synth/rtl/arty_top.v"
[[ $(grep -c '^module arty_top_txhdl_chan #' "$gold") == 1 ]]
sed -n '/^module arty_top_txhdl_chan #/,/^endmodule/p' "$gold" > "$dir/gold.v"
for width in 352 273 300 284; do
    cd "$dir/mapped/$width"
    iverilog -g2012 -s glbl -s compare -y "$libs" -DWIDTH="$width" -DCANDIDATE="metadata_$kind" \
        -o sim "$dir/gold.v" mapped.v "$here/compare.sv" >compile.log 2>&1 || { tail compile.log; exit 1; }
    vvp sim >sim.log 2>&1 || { tail sim.log; exit 1; }
    if grep -Ei 'collision|warning|error' sim.log; then exit 1; fi
    grep -x "PASS $width 8192 24" sim.log
done
