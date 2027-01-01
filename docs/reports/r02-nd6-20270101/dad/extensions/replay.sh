#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
x1="$root/docs/reports/r02-20270101/extensions/mii"
tops=$(realpath "$1")
work=$(realpath "$2")
(cd "$tops" && sha256sum -c "$here/inputs.sha256")
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden:${PYTHONPATH:-}"
unset PYTHONOPTIMIZE
python3 "$here/startup.py" build "$work"
build() {
    mkdir -p "$work/$1"
    verilator --binary --timing -j 4 -Wno-fatal --top-module calendar_tb --Mdir "$work/$1/obj" \
      "$work/top.sv" "$tops/$2/arty_top.v" "$root"/rtl/hdl/arty_debug_{load,sfd,peers,samples,uart}.v \
      >"$work/$1/build.log" 2>&1
}
build compact rtl &
one=$!
build sfd synth/rtl &
two=$!
build plain plain &
three=$!
wait "$one"
wait "$two"
wait "$three"
python3 "$x1/verify.py" "$work" >"$work/results.csv"
diff -u "$x1/results.csv" "$work/results.csv"
python3 "$here/startup.py" audit "$work"
diff -u "$here/startup.csv" "$work/startup.csv"
