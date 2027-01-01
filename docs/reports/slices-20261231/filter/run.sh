#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Isolated replay. All generated profiles, keys and images must stay local.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
ref=$(realpath "${1:?expected shared selector run with verify/ and synth/rtl/}")
base=$(realpath "${2:?expected region placement of the shared selector}")
keys=$(realpath "${3:?expected private test keys}")
work=$(realpath -m "${4:?expected new work directory}")
export CARGO_NET_OFFLINE=true CARGO_TARGET_DIR="$work/build"
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
export GLAUCIDE_COSIM_OUTPUT="$work/cosim" COSIM_TOOL_TARGET_DIR="$work/fst"
unset PYTHONOPTIMIZE GLAUCIDE_COSIM_DIR
mkdir "$work"
export TMPDIR="$work"
cd "$root"
(cd "$ref" && sha256sum -c "$here/../selection/input.sha256")
python3 "$here/../check.py" density/region "$base"
mkdir -p "$work/project/tools"
cp -R Cargo.toml Cargo.lock rtl "$work/project/"
cp -R tools/cargo "$work/project/tools/"
ln -s "$root/third_party" "$work/project/third_party"
ln -s "$root/tools/golden" "$work/project/tools/golden"
git show 5af99c3:rtl/src/clock_filter.rs > "$work/original.rs"
cd "$work"
cp "$ref/shared.rs" project/rtl/src/selection.rs
patch -s --fuzz=0 -o project/rtl/src/clock_filter.rs.tmp original.rs "$here/change.patch"
mv project/rtl/src/clock_filter.rs.tmp project/rtl/src/clock_filter.rs
grep -E '  (original.rs|project/rtl/src/.*)$' "$here/input.sha256" | sha256sum -c -
bin="$CARGO_TARGET_DIR/release"
cd project
cargo build --release --locked -p ntp_fpga --bin top_gen --bin formal_gen
cargo test --release --locked -p ntp_fpga --no-run --message-format=json > "$work/manifest.jsonl"
cargo test --release --locked -p ntp_fpga -- --include-ignored
cd "$work"
"$bin/top_gen" "$work/rtl" --with-client --native32 --split-clocks --fr-upstream --cmac-server-keys="$keys"
bash "$here/generate.sh" "$bin/top_gen" "$work" "$keys"
GLAUCIDE_SERIAL_SYNTH=1 GLAUCIDE_SYNTH_ONLY=1 vivado -mode batch -nojournal -nolog \
    -source "$root/tools/vivado/bringup_debug.tcl" -tclargs "$work/rtl" "$work/synth" --sfd-latency
bash "$here/proofs.sh" "$ref" "$work" "$work/partition" | tee partition.txt
diff -u "$here/equivalence.txt" partition.txt
python3 "$here/replay.py" "$work/partition/sfd" "$work/cycles" | grep '^PASS' > cycles.txt
diff -u "$here/cycles.txt" cycles.txt
python3 "$here/negative.py" "$work/cycles" | diff -u "$here/negative.txt" -
cd "$root"
FORMAL_GENERATOR="$bin/formal_gen" FORMAL_WORK_DIR="$work/formal" bash tools/formal/prove.sh clock_filter prove 3
bash "$here/../../offline-20261231/paths.sh" "$work/rtl/arty_top.v" "$bin/formal_gen" "$work/paths-check"
bash tools/cosim/run.sh --inventory "$work/manifest.jsonl" --jobs 6 --timeout 1200 clock_filter
python3 "$here/cosim.py" "$work"/cosim/full.*/results.csv | diff -u "$here/cosim.csv" -
cd "$work"
bash "$here/../replay.sh" "$work/synth/post_synth.dcp" "$work/region" region
vivado -mode batch -nojournal -nolog -source "$here/../selection/pair/sync.tcl" \
    -tclargs "$work/region/route/post_route.dcp" "$work/region/sync.tsv"
vivado -mode batch -nojournal -nolog -source "$here/banks.tcl" \
    -tclargs "$base/route/post_route.dcp" "$work/region/route/post_route.dcp" "$work/banks.csv"
python3 "$here/../compare.py" "$base" "$work/region" | sed 's/^region,/filter,/' > comparison.csv
python3 "$here/packing.py" "$base" "$work/region" > packing.csv
cat comparison.csv packing.csv banks.csv
