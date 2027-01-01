#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../..")
mkdir "$2"
cat "$here/top.sv" >"$2/test.sv"
# Same boot as the previous synchronized series. A step invalidates sync.
sed '/^  always @(posedge net)/d' "$here/../s01-turn-20270101/locked.svh" >>"$2/test.sv"
echo endmodule >>"$2/test.sv"
verilator --binary --timing -j 4 -Wno-fatal --top-module resume_tb --Mdir "$2/obj" \
   -DCHECK_METADATA "$2/test.sv" "$1" "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$2/build.log" 2>&1
