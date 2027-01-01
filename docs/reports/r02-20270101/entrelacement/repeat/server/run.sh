#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/e2-server.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cp "$here/repeat.rs" "$work/rtl/tests/support/e2_repeat.rs"
printf '\ninclude!("support/e2_repeat.rs");\n' >> "$work/rtl/tests/ntp_server_native32.rs"
cd "$work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target"
cargo test --offline --locked -p ntp_fpga --test ntp_server_native32 -- r02_e2_two_ways_then_repeated_date --exact
diff -u "$here/results.csv" rtl/two_ways.csv
