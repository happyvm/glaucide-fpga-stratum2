#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
hdl="$here/../../../rtl/hdl"
mkdir -p "$2"
verilator --binary --timing -j 8 -Wno-fatal --top-module route_top_tb --Mdir "$2/obj" -DCHECK_METADATA "$here/top.sv" "$1" "$hdl"/arty_debug_{load,sfd,peers,samples,uart}.v >"$2/build.log" 2>&1
