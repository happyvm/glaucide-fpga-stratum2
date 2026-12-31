#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected split-clock top}")
scratch=$(realpath -m "${2:?expected scratch directory}")
mkdir -p "$scratch"
cd "$scratch"
sed -n '/^module arty_top_mii_tx(/,/^endmodule$/p' "$top" > mac.v
test "$(grep -c '^module ' mac.v)" = 1
iverilog -g2012 -s edges -o edges.vvp mac.v "$d/edges.sv"
vvp -n edges.vvp
