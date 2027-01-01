#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
base="$here/../s01-top-20270101"
hdl="$here/../../../rtl/hdl"
mkdir -p "$2"
sed '/^endmodule$/d' "$base/top.sv" >"$2/top.sv"
cat "$here/../s01-mixed-20270101/monitor.svh" "$here/../s01-idle-20270101/monitor.svh" "$here/monitor.svh" >>"$2/top.sv"
echo endmodule >>"$2/top.sv"
verilator --binary --timing -j 8 -Wno-fatal --top-module route_top_tb --Mdir "$2/obj" -DCHECK_METADATA "$2/top.sv" "$1" "$hdl"/arty_debug_{load,sfd,peers,samples,uart}.v >"$2/build.log" 2>&1
