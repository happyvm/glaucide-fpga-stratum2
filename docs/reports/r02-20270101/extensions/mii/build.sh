#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
mkdir "$2"
verilator --binary --timing -j 4 -Wno-fatal --top-module calendar_tb --Mdir "$2/obj" \
    -I"$here/../../entrelacement/delayed" "$here/top.sv" "$1" \
    "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$2/build.log" 2>&1
