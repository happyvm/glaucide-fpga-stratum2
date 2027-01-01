#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run after prepare.sh. All outputs stay local to the isolated experiment.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
run=$(realpath "${1:?expected a prepared run directory}")
keys=$(realpath "${2:?expected local synthetic benchmark file}")
cd "$run"
[[ -d project && ! -e verify && ! -e synth && ! -e area ]]
export CARGO_TARGET_DIR="$run/build"
(cd project && cargo build --locked --release -p ntp_fpga --bin top_gen --bin formal_gen)
gen="$run/build/release/top_gen"
mkdir verify
native=(--with-client --native32)
split=("${native[@]}" --split-clocks --fr-upstream)
signed=("${split[@]}" --cmac-server-keys="$keys")
"$gen" verify/server
"$gen" verify/native "${native[@]}"
"$gen" verify/plain "${split[@]}"
"$gen" verify/rtl "${signed[@]}"
"$gen" verify/full "${signed[@]}" --full-metadata
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$run/verify/rtl" "$run/synth" --sfd-latency
bash "$here/../replay.sh" "$run/synth/post_synth.dcp" "$run/area" area
