#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "${1:?selector replay directory}"
sed "s/^  assign jcode = .*/  assign jcode = {1'b0, stats_data[211:178]};/" trial.v > truncated.v
sed "s/^  assign jcode = .*/  assign jcode = {|stats_data[241:212], stats_data[211:179], 1'b0};/" trial.v > rounded.v
for design in trial truncated rounded; do
    iverilog -g2012 -s limits -o limit gold.v "$design.v" "$here/limits.sv"
    if vvp limit > "$design.log"; then
        [[ $design == trial ]]
        grep '^PASS' trial.log
    else
        [[ $design != trial ]]
        grep -q 'interface mismatch' "$design.log"
        echo "PASS $design control $(sed -n 's/^.*interface mismatch //p' "$design.log")"
    fi
done
