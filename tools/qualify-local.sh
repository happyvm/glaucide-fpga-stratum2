#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Full offline check of the split SFD reference. No device access.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
report=$root/docs/reports/offline-20261231
candidate=$root/docs/reports/retry-20261231
store=$root/docs/reports/store-20261231
previous=$root/docs/reports/qualification-20261231
export CARGO_NET_OFFLINE=true PYTHONDONTWRITEBYTECODE=1
export CARGO_BUILD_JOBS=${CARGO_BUILD_JOBS:-2} RUST_TEST_THREADS=${RUST_TEST_THREADS:-3}
export CARGO_PROFILE_RELEASE_OPT_LEVEL=${CARGO_PROFILE_RELEASE_OPT_LEVEL:-1}
export CARGO_PROFILE_RELEASE_CODEGEN_UNITS=${CARGO_PROFILE_RELEASE_CODEGEN_UNITS:-256}
export PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
mkdir -p out
work=$(mktemp -d "$root/out/offline.XXXXXXXX")
echo "Artifacts $work"
git rev-parse HEAD > "$work/revision.txt"
git status --porcelain --untracked-files=normal > "$work/changes.txt"
export GLAUCIDE_COSIM_OUTPUT="$work/replay"
export COSIM_TOOL_TARGET_DIR=${COSIM_TOOL_TARGET_DIR:-"$root/out/cosim/tool-target"}
cargo build --offline --locked --release -p ntp_fpga --bin formal_gen --bin top_gen
bin=$(realpath "${CARGO_TARGET_DIR:-target}/release")
python3 "$report/../tx-expiry-20261230/profiles.py" "$bin/top_gen" "$work/profiles" > "$work/profiles.csv"
diff -u "$candidate/profiles.csv" "$work/profiles.csv"
top=$work/profiles/rtl/arty_top.v
cargo test --release --offline --locked -p ntp_fpga --no-run --message-format=json > "$work/tests.jsonl"
cargo test --release --offline --locked -p ntp_fpga --no-fail-fast > "$work/all.log" 2>&1
cargo test --release --offline --locked -p ntp_fpga --test clock_disc -- --ignored > "$work/long.log" 2>&1
python3 "$report/../inventory-20261230/inventory.py" --candidate "$work/all.log" "$work/long.log"
bash "$previous/run.sh" checks
python3 tools/formal/contracts.py
python3 tools/formal/arty_metadata.py "$top"
python3 "$report/../upstream-step-20261230/check.py" "$top" --mutations
bash "$previous/run.sh" proofs
bash "$report/induction.sh" "$bin/formal_gen" "$work/formal"
bash "$report/transport.sh" "$bin/formal_gen" "$work/transport"
bash "$report/server.sh" "$bin/formal_gen" "$work/server"
bash "$report/paths.sh" "$top" "$bin/formal_gen" "$work/paths-proof"
python3 "$report/header.py" "$bin/formal_gen" "$work/header"
python3 "$report/compose.py" "$top" "$work/composed"
python3 "$report/serializer.py" "$top" "$work/serializer"
python3 "$report/cadence.py" "$top" "$work/cadence"
python3 "$report/resolution.py" "$bin/formal_gen" "$work/resolution"
python3 "$report/rotation.py" "$top" "$work/rotation"
python3 "$report/stamps.py" "$top"
python3 "$report/alarm.py" "$top"
python3 "$candidate/service.py" "$top" "$work/service"
python3 "$candidate/arbiter.py" "$top" "$work/arbiters"
python3 "$candidate/tail.py" "$top" "$work/tail"
python3 "$candidate/prefix.py" "$top" "$work/prefix"
python3 "$candidate/entry.py" "$top" "$work/entry"
python3 "$candidate/collect.py" "$top" "$work/collect"
python3 "$candidate/udp.py" "$top" "$work/udp"
python3 "$candidate/passages.py" "$top" "$work/passages"
python3 "$candidate/ip.py" "$top" "$work/ip"
python3 "$candidate/budget.py" | diff -u "$candidate/budget.csv" -
python3 "$candidate/pause.py" "$top" "$work/pause" | diff -u "$candidate/pause.csv" -
bash "$previous/run.sh" mii
# Require a fresh implementation by default. Explicit reuse is limited to
# either identified SFD reference and requires all comparison reports.
if [[ -n ${SFD_REFERENCE:-} ]]; then
    base=$(realpath "$SFD_REFERENCE")
    python3 "$store/image.py" "$base" --reference
else
    base=$work
    bash "$candidate/route.sh" "$base"
    python3 "$store/image.py" "$base"
fi
bash "$previous/run.sh" timing "$base"
python3 "$candidate/panic.py" "$base/route/rtl/arty_top.v" "$work/panic"
bash "$store/run.sh" "$top" "$base/route/rtl/arty_top.v" "$work/store-proof"
args=()
for csv in "$@"; do args+=(--previous "$csv"); done
bash tools/cosim/run.sh --inventory "$work/tests.jsonl" --jobs "${COSIM_JOBS:-3}" --timeout 3600 "${args[@]}"
shopt -s nullglob
python3 tools/cosim/qualify.py --inventory "$work/tests.jsonl" \
    --fst2tb "$COSIM_TOOL_TARGET_DIR/release/fst2tb" --ordinary "$work/all.log" --long "$work/long.log" \
    --output "$work" "$@" "$work"/replay/full.*/results.csv
echo "PASS offline SFD $work"
