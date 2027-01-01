#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Offline build of the NTP unicast profile. No board connection.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../..")
work=$(realpath "$1")
keys=$(realpath "$2")
cd "$root"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$root/target}"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen >"$work/build.log" 2>&1
gen() {
    "$CARGO_TARGET_DIR/release/top_gen" "$work/$1" --with-client --native32 --split-clocks --fr-upstream "${@:2}"
}
gen rtl --cmac-server-keys="$keys" >"$work/gen.log" 2>&1
gen plain >>"$work/gen.log" 2>&1
cd "$work"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" \
    -tclargs "$work/rtl" "$work/synth" --sfd-latency >synth.log 2>&1
bash "$here/../slices-20261231/replay.sh" "$work/synth/post_synth.dcp" "$work/floor39" floor39 r02 >flow.log 2>&1
