#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prepare the three simulation designs without starting Vivado.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
work=$(realpath "$1")
keys=$(realpath "$2")
manifest=$(realpath "${3:-$here/inputs.sha256}")
test -f "$keys"
cd "$root"
export TMPDIR="$work" CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$work/target}"
cargo build --offline --locked --release -p ntp_fpga --bin top_gen
for mode in rtl plain; do
    args=()
    if [[ $mode == rtl ]]; then
        args=(--cmac-server-keys="$keys")
    fi
    "$CARGO_TARGET_DIR/release/top_gen" "$work/$mode" --with-client --native32 \
        --split-clocks --fr-upstream "${args[@]}"
done
tclsh "$root/docs/reports/tx-expiry-20261230/telemetry/instrument.tcl" \
    "$work/rtl" "$work/synth" --sfd-latency
(cd "$work" && sha256sum -c "$manifest")
