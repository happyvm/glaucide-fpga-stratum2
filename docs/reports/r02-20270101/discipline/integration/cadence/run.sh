#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
cd "$root"
mkdir -p out
work=$(mktemp -d "$root/out/d1-cadence.XXXXXXXX")
echo "Workspace $work" >&2
cp Cargo.toml Cargo.lock "$work/"
cp -R rtl "$work/"
ln -s "$root"/{third_party,tools} "$work/"
cd "$work"
# Restore the pre-confirmation RTL only inside this historical fixture.
patch --batch --fuzz=0 -R -p1 <"$here/witness.patch"
sha256sum -c "$here/legacy.sha256"
export TMPDIR="$work" CARGO_TARGET_DIR="$work/target" CARGO_NET_OFFLINE=true
cp "$here/cadence.rs" rtl/tests/support/cadence.rs
# Reuse the production client's test adapter, up to and including reply_bytes.
{
  echo '#![allow(dead_code,unused_imports)]'
  awk '/^fn reply_bytes/ {found=1} {print} found && /^}/ {exit}' rtl/tests/ntp_client.rs
  echo 'include!("support/cadence.rs");'
} >rtl/tests/d1_cadence.rs
cp "$here/variable/early.rs" rtl/tests/support/early.rs
# Build the one test harness, without standalone board generators.
sed -i '/^\[package\]$/a autobins = false' rtl/Cargo.toml
run_version() {
    local variant=$1
    # Change only the holdover condition in the disposable copy.
    python3 - "$variant" <<'PY'
from pathlib import Path
import sys
src = Path("rtl/src/servo.rs")
text = Path("servo-reference.rs").read_text()
age = "let holdover_age = (now - last_correction).slice::<16, 48>();"
expiry = "x8: past_8polls(holdover_age, pl) & !(proc & o_synced),"
if text.count(age) != 1 or text.count(expiry) != 1:
    raise SystemExit("Check current servo before reconstructing the old expiry")
if sys.argv[1] == "before":
    text = text.replace(age, "").replace(expiry, "x8: past_8polls(el, pl),")
elif sys.argv[1] == "age":
    text = text.replace(expiry, "x8: past_8polls(holdover_age, pl),")
src.write_text(text)
PY
    if [[ "$variant" == final ]]; then
        cargo test --release --offline --locked -p ntp_fpga --test d1_cadence
        diff -u "$here/cadence.csv" rtl/cadence.csv
        diff -u "$here/gaps.csv" rtl/gaps.csv
        diff -u "$here/variable/results.csv" rtl/variable.csv
    else
        cargo test --release --offline --locked -p ntp_fpga --test d1_cadence -- cadence::scheduled_samples --exact
        diff -u "$here/legacy-cadence.csv" rtl/cadence.csv
        diff -u "$here/$variant-gaps.csv" rtl/gaps.csv
    fi
}
cp rtl/src/servo.rs servo-reference.rs
case "${1:-all}" in
    all) run_version final; run_version age; run_version before ;;
    final|age|before) run_version "$1" ;;
    *) exit 2 ;;
esac
