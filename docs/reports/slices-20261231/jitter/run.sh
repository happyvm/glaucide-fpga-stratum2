#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# One isolated candidate. No board connection.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
sl=$(dirname "$here")
common="$sl/uart-crc-nd"
ref=$(realpath "${1:?shared selection run}")
base=$(realpath "${2:?reference region run}")
keys=$(realpath "${3:?private test keys}")
work=$(realpath -m "${4:?new local directory}")
export CARGO_NET_OFFLINE=true PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE GLAUCIDE_COSIM_DIR
mkdir "$work"
export TMPDIR="$work"
cd "$root"
(cd "$ref" && sha256sum -c "$sl/selection/input.sha256")
python3 "$sl/check.py" density/region "$base"
mkdir -p "$work/project/tools"
cp -R Cargo.toml Cargo.lock rtl "$work/project/"
cp -R tools/cargo tools/vivado "$work/project/tools/"
ln -s "$root"/{third_party,constraints} "$work/project/"
ln -s "$root/tools/golden" "$work/project/tools/"
cp "$ref/shared.rs" "$work/project/rtl/src/selection.rs"
patch -s --fuzz=0 -p1 -d "$work/project" < "$here/change.patch"
(cd "$work" && grep '  project/' "$here/input.sha256" | sha256sum -c -)
bash "$common/build.sh" "$work" "$keys"
bash "$common/test.sh" "$work" selection
python3 "$common/cosim.py" "$work" selection > "$work/cosim.csv"
diff -u "$here/cosim.csv" "$work/cosim.csv"
diff -qr "$ref/verify/server" "$work/server"
gen="$work/build/release/formal_gen"
FORMAL_STATIC_PEER_IDS=1 FORMAL_WORK_DIR="$work/formal" FORMAL_GENERATOR="$gen" \
    bash tools/formal/prove.sh selection prove 5
bash tools/formal/selection_metadata.sh "$gen"
bash "$common/synth.sh" "$work"
top="$work/synth/rtl/arty_top.v"
bash tools/formal/selected_stages.sh "$top"
python3 "$here/prove.py" "$ref" "$work" > "$work/equiv.log"
grep '^PASS' "$work/equiv.log" | diff -u "$here/equivalence.txt" -
python3 "$sl/selection/replay.py" "$ref/synth/rtl/arty_top.v" "$top" "$work/cycles" jitter > "$work/cycles.log"
bash "$here/limits.sh" "$work/cycles" > "$work/limits.log"
grep -h '^PASS' "$work"/{cycles,limits}.log | diff -u "$here/cycles.txt" -
bash "$common/route.sh" "$work"
cd "$work"
python3 "$sl/compare.py" "$base" region | sed 's/^region,/jitter,/' > comparison.csv
python3 "$sl/filter/packing.py" "$base" region selection jitter > packing.csv
inspect() {
    mkdir "$1"
    (cd "$1" && vivado -mode batch -nojournal -nolog -source "$sl/simplicity/inspect.tcl" \
        -tclargs "$2/route/post_route.dcp" > inspect.log 2>&1)
}
inspect before "$base"
inspect after "$work/region"
python3 "$here/banks.py" before/registers.tsv "$base/sites.tsv" after/registers.tsv region/sites.tsv > banks.csv
cat comparison.csv packing.csv banks.csv
