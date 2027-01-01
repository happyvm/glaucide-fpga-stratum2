#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "${1:?trial}"
sed '/^endmodule/d' project/rtl/hdl/arty_debug_uart.v > counters.v
cat "$here/counters.vh" >> counters.v
echo endmodule >> counters.v
cat > counters.sby <<'SBY'
[options]
mode prove
depth 3
[engines]
smtbmc z3
[script]
read_verilog -formal counters.v
chparam -set EVENTS 32 -set STATUS_WORDS 45 arty_debug_uart
prep -top arty_debug_uart
[files]
counters.v
SBY
sby -f counters.sby
