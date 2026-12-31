#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
rtl=$(realpath "${1:?expected generated arty_top.v}")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/step-proof.XXXXXXXX")
echo "Proof directory $work"
cd "$work"
# Preprocess without FORMAL so only the independent scoreboard is proved.
sed -n '/^module arty_top_core_server(/,/^endmodule$/p' "$rtl" > unit.v
test "$(grep -c '^module ' unit.v)" = 1
iverilog -g2012 -E -o pre.v unit.v
sed '/^endmodule$/d' pre.v > server.sv
cat "$here/epoch_monitor.sv" >> server.sv
echo endmodule >> server.sv
sby --prefix "$work/epoch" "$here/epoch.sby"
