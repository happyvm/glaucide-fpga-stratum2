#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/r02-d1-slew.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cp "$here/slew.rs" "$work/rtl/tests/d1.rs"
cd "$work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target"
cargo test --release --offline --locked -p ntp_fpga --test d1
diff -u "$here/slew.csv" rtl/slew.csv
diff -u "$here/events.csv" rtl/events.csv
