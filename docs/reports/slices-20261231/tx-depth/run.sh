#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Private experiment only, using the existing SFD reference and synthetic fixture.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
root=$(realpath "$sl/../../..")
base=$(realpath "${1:?original shared selector directory}")
net=$(realpath "${2:?reference net_auto}")
work=$(realpath -m "${3:?fresh directory}")
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
mkdir "$work"
cd "$work"
export TMPDIR="$work"
(cd "$base" && sha256sum -c "$sl/selection/input.sha256")
python3 "$sl/check.py" packing/net_auto "$net"
gold="$base/synth/rtl/arty_top.v"
python3 "$here/prepare.py" "$base/after" input
for group in sources ntp udp eth; do
    python3 "$here/prove.py" "$gold" "$group" "$work/$group"
done
python3 "$here/short.py" "$gold" "$work/short"
python3 "$here/mii.py" "$base/after/arty_top.v" "$work/input/arty_top.v" "$work/mii" > mii.csv
python3 "$here/polls.py" "$base/after/arty_top.v" "$work/input/arty_top.v" "$work/polls" > polls.csv
cmp mii.csv "$here/mii.csv"
cmp polls.csv "$here/polls.csv"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$work/input" "$work/synth" --sfd-latency >synth.log 2>&1
cmp "$base/synth/rtl/arty_top_board.v" synth/rtl/arty_top_board.v
python3 "$here/slots.py" "$gold" "$work/synth/rtl/arty_top.v" "$work/slots"
sha256sum input/arty_top.v synth/rtl/arty_top.v synth/rtl/arty_top_board.v synth/post_synth.dcp >input.sha256
bash "$sl/replay.sh" "$work/synth/post_synth.dcp" "$work/net_auto" net_auto tx-depth
cd net_auto
vivado -mode batch -nojournal -nolog -source "$sl/selection/pair/sync.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/sync.tsv" > sync.log 2>&1
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$PWD/route/post_route.dcp" "$PWD/resets" > resets.log 2>&1
bash "$here/report.sh" "$net" "$work"
