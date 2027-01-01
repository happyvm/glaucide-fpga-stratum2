#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
work=$(realpath "${1:?trial}")
keys=$(realpath "${2:?private test keys}")
cd "$work/project"
export CARGO_TARGET_DIR="$work/build" CARGO_NET_OFFLINE=true
cargo build -j 5 --release --locked -p ntp_fpga --bin top_gen --bin formal_gen
gen="$work/build/release/top_gen"
"$gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream --cmac-server-keys="$keys"
bash "$here/../filter/generate.sh" "$gen" "$work" "$keys"
cargo test -j 5 --release --locked -p ntp_fpga --no-run --message-format=json > "$work/manifest.jsonl"
