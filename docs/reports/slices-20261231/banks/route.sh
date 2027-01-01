#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Finish the trial from the banks-only post-synthesis checkpoint.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
sl=$(dirname "$here")
root=$(realpath "$sl/../../..")
cd "$(realpath "${1:?trial directory}")"
bash "$sl/replay.sh" "$PWD/banks/synth/post_synth.dcp" "$PWD/banks/net_auto" net_auto
run="$PWD/banks/net_auto"
dcp="$run/route/post_route.dcp"
vivado -mode batch -nojournal -nolog -source "$sl/selection/pair/sync.tcl" \
    -tclargs "$dcp" "$run/sync.tsv" > sync.log 2>&1
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$dcp" "$run/resets" > resets.log 2>&1
bash "$sl/memory/inspect.sh" "$run" "$PWD/banks-inspect" > banks-inspect.log 2>&1
