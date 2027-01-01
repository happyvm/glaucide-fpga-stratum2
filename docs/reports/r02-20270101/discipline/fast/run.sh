#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/r02-d1-loop.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
# Control group recorded before service steps were enabled. These three
# production files still matched 83143b8 in the ND6 reference.
for src in ntp_types selection servo; do
    git show "83143b8:rtl/src/$src.rs" >"$work/rtl/src/$src.rs"
done
ln -s "$root"/{third_party,tools} "$work/"
cp "$here/loop.rs" "$work/rtl/tests/d1_loop.rs"
cd "$work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target"
cargo test --release --offline --locked -p ntp_fpga --test d1_loop
diff -u "$here/loop.csv" rtl/loop.csv
