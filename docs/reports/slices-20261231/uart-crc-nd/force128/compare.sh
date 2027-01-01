#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compare the two UARTs under the same two reset distribution profiles.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
study=$(realpath "$here/../..")
original=$(realpath "${1:?original placement directory}")
uart=$(realpath "${2:?UART placement directory}")
out=${3:?output directory}
runs=()
manifest="$study/selection/input.sha256"
for dir in "$original" "$uart"; do
    expected=$(awk '$2=="synth/post_synth.dcp"{print $1}' "$manifest")
    [[ $expected =~ ^[0-9a-f]{64}$ ]]
    for profile in region force128; do
        run="$dir/$profile"
        [[ $(awk '{print $1}' "$run/input.sha256") == "$expected" ]] ||
            { echo "Unexpected synthesis checkpoint in $run" >&2; exit 1; }
        # Early region logs predate the optional "mode=" field.
        if [[ $profile == region ]]; then
            grep -Exq 'Reset experiment net 128 ->  on u_reset/rst_net( mode=CLOCK_REGION)?' "$run/route.log"
        else
            grep -Fxq 'Reset experiment net 128 -> 128 on u_reset/rst_net mode=' "$run/route.log"
        fi
        runs+=("$run")
    done
    manifest="$here/../uart/input.sha256"
done
mkdir "$out"
labels() {
    awk -F, 'BEGIN {OFS=",";split("reference-region reference-force128 uart-region uart-force128",names," ")}
        NR>1 {$1=names[NR-1]} {print} END {if(NR!=5)exit 1}'
}
python3 "$study/compare.py" "${runs[@]}" | labels >"$out/comparison.csv"
python3 "$study/density/measure_density.py" "${runs[@]}" | labels >"$out/controls.csv"
python3 "$here/../packing.py" --uart "${runs[@]}" >"$out/packing.csv"
