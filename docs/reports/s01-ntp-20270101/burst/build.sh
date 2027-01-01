#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
prev=$here/../../s01-turn-20270101
base=$here/../../s01-top-20270101
old=$here/../../s01-access-20270101
dest=$(realpath "$2")
mkdir "$dest"
{
  sed -e '/^endmodule$/d' -e 's/ || (reserve && grants!=0)//' -e '/^  initial if (.*"due=/,/^  end$/d' "$base/top.sv"
  sed -e '/wire .* usable=/d' -e '/^  wire .* winners=/,+1d' -e '/^  reg .*retained=/,$d' "$old/monitor.svh"
  cat "$here/multi.svh" "$here/../taps.svh" "$here/../../s01-passage-20270101/watch.svh" "$prev/monitor.svh"
} > "$dest/top.sv"
verilator --binary --timing -j 4 -Wno-fatal --top-module route_top_tb --Mdir "$dest/obj" \
      -DCHECK_METADATA -DDEFERRED "$dest/top.sv" "$1" "$here"/../../../../rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$dest/build.log" 2>&1
