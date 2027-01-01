#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run only in a new, private copy. Do not patch the production files.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/r02-step.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cd "$work"
export CARGO_TARGET_DIR="$work/target" TMPDIR="$work"
export CARGO_NET_OFFLINE=true PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
cp "$here/emit.rs" rtl/tests/export_d1.rs
export GLAUCIDE_STEP_REPORT="$work/rtl/step.csv"
cargo test --release --offline --locked -p ntp_fpga --test export_d1
cargo test --release --offline --locked -p ntp_fpga --test servo --test client_sync \
    --test sync_state --test d1_step | tee rust.log
unset GLAUCIDE_STEP_REPORT
diff -u "$here/step.csv" rtl/step.csv
grep -E '^test [a-zA-Z0-9_:]+ \.\.\. ok$' rust.log | sort >actual.txt
grep -E '^test [a-zA-Z0-9_:]+ \.\.\. ok$' "$here/rust.txt" | sort >expected.txt
diff -u expected.txt actual.txt
bash "$here/check.sh" "$work/rtl" "$work/formal" | tee formal.txt
diff -u "$here/formal.txt" formal.txt
bash "$here/../replay.sh" "$work/cosim" step | tee replay.log
grep -E '^(servo|client_sync|d1_step) ' replay.log >cosim.txt
diff -u "$here/cosim.txt" cosim.txt
