#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/e2-client.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cp "$here"/{repeat.rs,../../leap.csv} "$work/rtl/tests/support/"
printf '\ninclude!("support/repeat.rs");\n' >> "$work/rtl/tests/ntp_client.rs"
cd "$work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target"
cargo test --offline --locked -p ntp_fpga --test ntp_client -- r02_e2_repeated_second_client --exact
diff -u "$here/results.csv" rtl/repeat.csv
