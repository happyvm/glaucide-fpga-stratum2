#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Extract the exact tagged servo and retain its internal FORMAL assertions.
set -euo pipefail
top=${1:?expected a split-clock arty_top.v}
work=${2:?expected a working directory}
mkdir -p "$work"
here=$(cd "$(dirname "$0")" && pwd)
sed -n '/^module arty_top_core_sync_engine_servo(/,/^endmodule$/p' "$top" | sed '/^endmodule$/d' > "$work/servo.v"
test "$(grep -c '^module ' "$work/servo.v")" = 1
grep -q 'input leaps_valid' "$work/servo.v"
cat "$here/servo.vh" >> "$work/servo.v"
echo endmodule >> "$work/servo.v"
cd "$work"
cat >servo.sby <<'SBY'
[options]
mode prove
depth 5
[engines]
smtbmc z3
[script]
read_verilog -formal -DFORMAL -noautowire servo.v
prep -top arty_top_core_sync_engine_servo
[files]
servo.v
SBY
sby -f servo.sby
