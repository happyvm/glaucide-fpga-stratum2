#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compile in a private copy and compare the fixture's deterministic results.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/d1-qualification.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cd "$work"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-4} RUST_TEST_THREADS=${RUST_TEST_THREADS:-6}
sed -i '/^\[package\]$/a autobins = false' rtl/Cargo.toml
{
  echo '#![allow(dead_code,unused_imports)]'
  awk '/^fn reply_bytes/ {found=1} {print} found && /^}/ {exit}' rtl/tests/ntp_client.rs
  echo 'include!("support/qualification.rs");'
} >rtl/tests/d1_qualification.rs
cp "$here/qualification.rs" rtl/tests/support/
cargo test --release --offline --locked -p ntp_fpga --test d1_qualification
for file in cadence drift guards losses asymmetric asymmetric_fast; do
    diff -u "$here/$file.csv" "rtl/$file.csv"
done
