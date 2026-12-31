#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Full offline check of the split SFD reference. No device access.
set -euo pipefail
cd "$(dirname "$0")/.."
root=$PWD
report=$root/docs/reports/offline-20261231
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
diff -u "$report/../local-20261231/profiles.csv" "$work/profiles.csv"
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
python3 "$report/grace.py" "$work/grace"
python3 "$report/pause.py" "$top" "$work/pause" | diff -u "$report/pause.csv" -
bash "$previous/run.sh" mii
# Require a fresh implementation by default. Explicit reuse is limited to
# the identified SFD reference and requires all comparison reports.
if [[ -n ${SFD_REFERENCE:-} ]]; then
    base=$(realpath "$SFD_REFERENCE")
    (cd "$base" && sha256sum --check <<'HASHES'
bd7400e5b326e595e9df223eb07a65000e890b4828161cefbce7a0e752cc2709  route/post_route.dcp
307ccb9053ea4b0939f815ba83f09b79ac69005ee1d4eca7792d5e5c916fefc4  final/arty_sfd.bit
HASHES
    )
else
    base=$work
    bash "$report/route.sh" "$base"
fi
bash "$previous/run.sh" timing "$base"
args=()
for csv in "$@"; do args+=(--previous "$csv"); done
bash tools/cosim/run.sh --inventory "$work/tests.jsonl" --jobs "${COSIM_JOBS:-3}" --timeout 3600 "${args[@]}"
shopt -s nullglob
python3 tools/cosim/qualify.py --inventory "$work/tests.jsonl" \
    --fst2tb "$COSIM_TOOL_TARGET_DIR/release/fst2tb" --ordinary "$work/all.log" --long "$work/long.log" \
    --output "$work" "$@" "$work"/replay/full.*/results.csv
echo "PASS offline SFD $work"
