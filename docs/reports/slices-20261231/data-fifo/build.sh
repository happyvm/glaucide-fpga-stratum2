#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
base=$(realpath "${1:?expected source directory with after/ and synth/}")
work=$(realpath -m "${2:?expected fresh directory}")
kind=${3:?expected completion or payload}
python3 "$here/prepare.py" "$base/after" "$work/input" "$kind"
cd "$work"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$work/input" "$work/synth" --sfd-latency
bash "$here/../replay.sh" "$work/synth/post_synth.dcp" "$work/region" region
vivado -mode batch -nojournal -nolog -source "$here/../selection/pair/sync.tcl" \
    -tclargs "$work/region/route/post_route.dcp" "$work/region/sync.tsv"
