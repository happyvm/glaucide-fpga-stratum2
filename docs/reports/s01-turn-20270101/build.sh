#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
base=$here/../s01-top-20270101
old=$here/../s01-access-20270101
hdl=$here/../../../rtl/hdl
mkdir "$2"
case "$3" in
  before) flags=() ;;
  after) flags=(-DDEFERRED) ;;
  *) exit 2 ;;
esac
# Keep the old credit checks. The new monitor distinguishes fresh from
# previously authorized grants while the global reservation is asserted.
sed -e '/^endmodule$/d' -e 's/ || (reserve && grants!=0)//' "$base/top.sv" >"$2/top.sv"
sed -e '/wire .* usable=/d' -e '/^  wire .* winners=/,+1d' -e '/^  reg .*retained=/,$d' "$old/monitor.svh" >>"$2/top.sv"
if [[ ${4:-} == locked ]]; then cat "$here/locked.svh" >>"$2/top.sv"; fi
cat "$here/monitor.svh" >>"$2/top.sv"
verilator --binary --timing -j 4 -Wno-fatal --top-module route_top_tb --Mdir "$2/obj" \
    -DCHECK_METADATA "${flags[@]}" "$2/top.sv" "$1" "$hdl"/arty_debug_{load,sfd,peers,samples,uart}.v >"$2/build.log" 2>&1
