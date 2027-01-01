#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Serial, local replay. Never load a board. Generated sources contain bench keys.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../..")
base=$(realpath "${1:?expected shared-accumulator run}")
reference=$(realpath "${2:?expected region reference directory}")
work=$(realpath -m "${3:?expected new work directory}")
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden${PYTHONPATH:+:$PYTHONPATH}"
unset PYTHONOPTIMIZE
: "${XILINX_VIVADO:?Vivado installation with unisims}"
mkdir "$work"
cd "$work"
(cd "$base" && sha256sum -c "$here/../selection/input.sha256")
python3 "$here/../check.py" density/region "$reference"
bash "$root/tools/formal/arty_channel.sh" "$base/after/arty_top.v" > txhdl.log
bash "$here/inspect.sh" "$reference" "$work/base-inspect" > base-inspect.log 2>&1
for kind in distributed block; do
    bash "$here/build.sh" "$base" "$work/$kind" "$kind" > "$kind.log" 2>&1
    cmp "$base/synth/rtl/arty_top_board.v" "$kind/synth/rtl/arty_top_board.v"
    python3 "$here/prepare.py" "$base/plain" "$work/$kind/plain" "$kind"
    bash "$here/metadata.sh" "$work/$kind"
    bash "$here/map.sh" "$work/$kind/mapped" "$kind"
    bash "$here/compare.sh" "$work/$kind" "$kind"
    bash "$here/inspect.sh" "$work/$kind/region" "$work/$kind-inspect" > "$kind-inspect.log" 2>&1
done
python3 "$here/prove.py" "$base" "$work" distributed block > proof.csv
python3 "$here/negative.py" "$work" > negative.csv
python3 "$here/mii.py" "$base" "$work" distributed block > mii.csv
bash "$here/mixed.sh" "$base" "$work" > mix-summary.log
cmp "$here/../channels.csv" "$work/mix/gold/channels.csv"
python3 "$here/test_memory_review.py" "$work/block/region"
python3 "$here/summary.py" "$work" > metadata.csv
for file in proof negative mii metadata; do diff -u "$here/$file.csv" "$file.csv"; done
python3 "$here/../compare.py" "$reference" distributed/region block/region \
    | awk -F, 'BEGIN {OFS=","} NR==3 {$1="distributed"} NR==4 {$1="block"} {print}' > comparison.csv
python3 "$here/packing.py" "$reference" "$work" > packing.csv
cat comparison.csv packing.csv
