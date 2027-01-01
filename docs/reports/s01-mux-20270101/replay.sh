#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
ulimit -c 0
here=$(dirname "$(realpath "$0")")
prev=$here/../s01-turn-20270101
base=$here/../s01-top-20270101
old=$here/../s01-access-20270101
work=$(realpath "$3")
mkdir "$work"
{
  sed -e '/^endmodule$/d' -e 's/ || (reserve && grants!=0)//' "$base/top.sv"
  sed -e '/wire .* usable=/d' -e '/^  wire .* winners=/,+1d' -e '/^  reg .*retained=/,$d' "$old/monitor.svh"
  cat "$here/watch.svh" "$prev/monitor.svh"
} > "$work/top.sv"
for version in compact sfd;do
    rtl=$(realpath "$1")
    if [[ $version == sfd ]]; then rtl=$(realpath "$2"); fi
    dst=$work/$version
    mkdir "$dst"
    verilator --binary --timing -j 4 -Wno-fatal --top-module route_top_tb --Mdir "$dst/obj" \
      -DCHECK_METADATA -DDEFERRED "$work/top.sv" "$rtl" "$here"/../../../rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v >"$dst/build.log" 2>&1
    python3 "$here/simulate.py" "$dst" >"$dst/cases.log"
done
