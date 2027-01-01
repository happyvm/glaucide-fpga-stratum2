#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Isolated full replay. No board connection. Keep generated tops private.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
root=$(realpath "$sl/../../..")
m="$sl/memory"
base=$(realpath "${1:?original shared-selector run}")
net=$(realpath "${2:?reference net_auto run}")
work=$(realpath -m "${3:?new private directory}")
: "${XILINX_VIVADO:?Vivado installation with UNISIM}"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
mkdir "$work"
cd "$work"
export TMPDIR="$work"
(cd "$base" && sha256sum -c "$sl/selection/input.sha256")
python3 "$sl/check.py" packing/net_auto "$net"
python3 "$m/prepare.py" "$base/after" banks/input banks
python3 "$m/prepare.py" "$base/plain" banks/plain banks
(cd banks && GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$PWD/input" "$PWD/synth" --sfd-latency >synth.log 2>&1)
cmp "$base/synth/rtl/arty_top_board.v" banks/synth/rtl/arty_top_board.v
bash "$root/tools/formal/arty_channel.sh" "$base/after/arty_top.v" >channel.txt
python3 "$m/prove.py" "$base" "$work" banks >proof.csv
python3 "$m/negative.py" "$work" banks >negative.csv
bash "$m/metadata.sh" "$work/banks"
bash "$m/map.sh" "$work/banks/mapped" banks
bash "$m/compare.sh" "$work/banks" banks >mapped.txt
python3 "$m/summary.py" "$work" banks >metadata.csv
python3 "$m/mii.py" "$base" "$work" banks >mii.csv
bash "$m/mixed.sh" "$base" "$work" banks >mix-summary.log
cmp "$sl/channels.csv" mix/gold/channels.csv
for file in channel.txt proof.csv negative.csv mapped.txt metadata.csv mii.csv; do
    diff -u "$here/$file" "$file"
done
bash "$m/inspect.sh" "$net" "$work/base-inspect" >base-inspect.log 2>&1
bash "$here/route.sh" "$work"
bash "$here/report.sh" "$net" "$work"
