#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "${1:?trial}"
bash "$here/../replay.sh" "$PWD/synth/post_synth.dcp" "$PWD/region" region
vivado -mode batch -nojournal -nolog -source "$here/../selection/pair/sync.tcl" \
    -tclargs "$PWD/region/route/post_route.dcp" "$PWD/region/sync.tsv" > sync.log 2>&1
