#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../..")
sl=$here/../slices-20261231
work=$(realpath "$1")
keys=$(realpath "$2")
cd "$root"
cargo build --offline --release -p ntp_fpga --bin top_gen >"$work/build.log" 2>&1
target/release/top_gen "$work/rtl" --with-client --native32 --split-clocks --fr-upstream \
    --cmac-server-keys="$keys" >"$work/gen.log" 2>&1
cd "$work"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" \
    -tclargs "$work/rtl" "$work/synth" --sfd-latency >synth.log 2>&1
bash "$sl/replay.sh" "$work/synth/post_synth.dcp" "$work/floor39" floor39
