#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected compact split RTL}")
work=$(realpath -m "${2:?expected scratch directory}")
mkdir -p "$work"
cd "$work"
sed -n '/^module arty_top_core_sync_engine_leap_apply(/,/^endmodule$/p' "$top" > unit.v
test "$(grep -c '^module ' unit.v)" = 1
# The separate notice bench proves availability of the real command channel.
iverilog -g2012 -E -o bare.v unit.v
sed '/^module arty_top_core_sync_engine_leap_apply(/a\  output [66:0] probe,
     /^endmodule/i\  assign probe = {armed, armed_boundary, consumed, consumed_boundary};
    ' bare.v > controller.v
cp "$d/deadline.sv" "$d/deadline.sby" .
sby -f deadline.sby
