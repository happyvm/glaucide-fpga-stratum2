#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Local experiment only. Generated sources contain bench keys.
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
inspect() {
    vivado -mode batch -nojournal -nolog -source "$here/paths.tcl" \
        -tclargs "$1/route/post_route.dcp" "$work/$2-timing.csv" > "$2-timing.log" 2>&1
}
inspect "$reference" base
for kind in completion payload; do
    python3 "$here/prepare.py" "$base/plain" "$work/$kind/plain" "$kind"
    bash "$here/build.sh" "$base" "$work/$kind" "$kind" > "$kind.log" 2>&1
    inspect "$work/$kind/region" "$kind"
    bash "$here/../../store-20261231/run.sh" "$work/$kind/input/arty_top.v" \
        "$work/$kind/synth/rtl/arty_top.v" "$work/$kind/suite" > "$kind/suite.log" 2>&1
done
python3 "$here/map.py" "$base" "$work" > map.log
for unit in arty_top_core_{udp4_tx,udp6_tx,tx_path_store}; do
    diff -u "$here/$unit.csv" "$unit/banks.csv"
done
python3 "$here/transition.py" "$base" "$work" > transition.csv
python3 "$here/prove.py" "$work" induction protocol cover pause collision > proof.csv
python3 "$here/sim.py" "$work" arty_top_core_udp4_tx arty_top_core_udp6_tx > udp.csv
python3 "$here/sim.py" "$work" arty_top_core_tx_path_store > tx.csv
python3 "$here/../memory/mii.py" "$base" "$work" completion payload > mii.csv
bash "$here/mixed.sh" "$base" "$work" > mixed.log
cmp "$here/../channels.csv" "$work/mix/gold/channels.csv"
diff -u "$here/../memory/mii.csv" mii.csv
for file in transition proof udp tx; do diff -u "$here/$file.csv" "$file.csv"; done
python3 "$here/../compare.py" "$reference" completion/region payload/region \
    | awk -F, 'BEGIN {OFS=","} NR==3 {$1="completion"} NR==4 {$1="payload"} {print}' > comparison.csv
python3 "$here/packing.py" "$reference" "$work" > packing.csv
cat comparison.csv packing.csv
