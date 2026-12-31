#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected split RTL}")
work=$(realpath -m "${2:?expected scratch directory}")
mkdir -p "$work"
cd "$work"
sed -n '/^module arty_top_core_lat(/,/^endmodule$/p' "$top" > unit.v
test "$(grep -c '^module ' unit.v)" = 1
test "$(grep -c 'ASYNC_REG = "TRUE"' unit.v)" = 2
test "$(grep -c 'always @(posedge clk_tx)' unit.v)" = 1
iverilog -g2012 -s convert -o convert unit.v "$d/convert.sv"
vvp convert | tee conversion.csv
# Model the asynchronous TX clock as zero or one visible edge per net cycle.
sed '/^module arty_top_core_lat(/a\  input tx_edge, output [36:0] probe,
    s/always @(posedge clk_tx) begin/always @(posedge clk_net) if (rst_tx || tx_edge) begin/
    /^endmodule/i\  assign probe = {phase, sample, stable, prior, tick, remaining, wait_w};
    ' unit.v > slot.v
cp "$d/slot.sby" "$d/contract.sv" .
sby -f slot.sby prove
sby -f slot.sby cover
