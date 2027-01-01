#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
dir=$(realpath -m "${1:?expected a new directory}")
kind=${2:?expected distributed, block or banks}
source="$here/$kind.v"
if [[ $kind == banks ]]; then source="$here/../banks/banks.v"; fi
for width in 352 273 300 284; do
    mkdir -p "$dir"
    mkdir "$dir/$width"
    cd "$dir/$width"
    vivado -mode batch -nojournal -nolog -source "$here/map.tcl" \
        -tclargs "$source" "$kind" "$width" > synth.log 2>&1 || { tail synth.log; exit 1; }
    grep 'Inferred ' synth.log |tail -1
done
