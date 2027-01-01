#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
top=$(realpath "$1")
dest=$(realpath -m "$2")
mkdir -p "$dest"
export TMPDIR="$dest"
verilator --binary --timing -j 4 -Wno-fatal --top-module dad_tb --Mdir "$dest/obj" \
    "$here/dad.sv" "$top" "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v \
    > "$dest/build.log" 2>&1
