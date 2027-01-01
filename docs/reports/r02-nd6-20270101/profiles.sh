#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Generate both Verilog profiles locally. Only use the Tcl text transformation.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../../.."
work=$(realpath "$1")
keys=$(realpath "$2")
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$work/build}"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
"$CARGO_TARGET_DIR/release/top_gen" "$work/rtl" --with-client --native32 \
    --split-clocks --fr-upstream --cmac-server-keys="$keys" >"$work/generation.log" 2>&1
cat >"$work/prepare.tcl" <<'TCL'
proc set_param {args} {}
set dir [file normalize tools/vivado]
set fd [open [file join $dir bringup_debug.tcl] r]
set body [read $fd]
close $fd
set stop [string first "\nread_verilog \$sources" $body]
if {$stop < 0} {error "missing read_verilog boundary"}
set helper [string range $body 0 $stop]
set anchor {set script_dir [file dirname [file normalize [info script]]]}
if {[string first $anchor $helper] < 0} {error "missing script_dir"}
eval [string map [list $anchor [list set script_dir $dir]] $helper]
TCL
tclsh "$work/prepare.tcl" "$work/rtl" "$work/synth" --sfd-latency
(cd "$work"; sha256sum rtl/arty_top.v synth/rtl/arty_top.v)
