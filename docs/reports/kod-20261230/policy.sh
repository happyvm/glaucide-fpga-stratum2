#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Keep the diagnostic outside the Rust test inventory. Use a private copy.
set -euo pipefail
work=$(realpath -m "${1:?expected new scratch directory}")
mkdir "$work"
d=$(dirname "$(realpath "$0")")
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$PWD/tools" "$PWD/third_party" "$work/"
cp "$d/policy.rs" "$work/rtl/tests/support/observe_kod.rs"
printf '\ninclude!("support/observe_kod.rs");\n' >> "$work/rtl/tests/ntp_client.rs"
# Only the library and ntp_client are needed for this isolated probe.
sed -i '/^\[package\]/a autobins = false' "$work/rtl/Cargo.toml"
cd "$work"
CARGO_TARGET_DIR="$work/target" cargo test --offline --locked --release -p ntp_fpga \
    --test ntp_client -- observe_kod_policy --exact --nocapture > run.log
grep -q '^test result: ok. 1 passed' run.log
test "$(grep -c '^OBS ' run.log)" = 36
echo 'ip,mode,code,slots,immediate_misses,samples,withdrawals,retries_by_2s'
sed -n 's/^OBS //p' run.log
