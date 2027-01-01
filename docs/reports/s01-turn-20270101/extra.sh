#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Read the private routed checkpoint without editing the implementation.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../..")
sl=$here/../slices-20261231
cd "$1"
input=$PWD/floor39/route/post_route.dcp
vivado -mode batch -nojournal -nolog -source "$sl/tx-depth/density/release.tcl" \
    -tclargs "$input" 39 "$PWD/released" >release.log 2>&1
vivado -mode batch -nojournal -nolog -source "$sl/selection/pair/sync.tcl" \
    -tclargs "$input" "$PWD/floor39/sync.tsv" > sync.log 2>&1
vivado -mode batch -nojournal -nolog -source "$root/tools/vivado/report_resets.tcl" \
    -tclargs "$input" "$PWD/resets" > resets.log 2>&1
