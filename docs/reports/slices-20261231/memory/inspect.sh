#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
dir=$(realpath "${1:?expected a routed trial directory}")
dest=$(realpath -m "${2:?expected fresh output directory}")
cd "$(dirname "$dest")"
vivado -mode batch -nojournal -nolog -source "$here/inspect.tcl" \
    -tclargs "$dir/route/post_route.dcp" "$dest"
