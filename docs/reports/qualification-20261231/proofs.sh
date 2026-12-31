#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Rerun local proofs on three split-clock variants.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
reports=$(dirname "$here")
src=$(realpath "${1:?expected profiles directory}")
work=$(realpath -m "${2:?expected fresh work directory}")
mkdir "$work"
unset PYTHONOPTIMIZE
top=$src/rtl/arty_top.v
full=$src/full/arty_top.v
plain=$src/plain/arty_top.v
tx="$reports/tx-accuracy-20261230"
route="$reports/tx-admission-20261230/proof"
export PYTHONDONTWRITEBYTECODE=1
python3 "$reports/cdc-20261230/commit/prove.py" "$top" --mutations > "$work/commit.txt"
echo 'PASS commit'
python3 "$route/run.py" "$top" "$work/route" --same "$full" --same "$plain" > "$work/route.txt"
diff -u "$route/results.txt" "$work/route.txt"
echo 'PASS route'
python3 "$tx/queue/run.py" "$top" "$work/queue" --same "$full" --same "$plain" --mutations > "$work/queue.txt"
diff -u <(tail -n +4 "$tx/queue/results.txt") <(tail -n +4 "$work/queue.txt")
echo 'PASS queue'
bash "$tx/cross/run.sh" "$top" "$full" "$plain" "$work/cross" > "$work/cross.txt"
diff -u <(tail -n +4 "$tx/cross/read.txt") <(tail -n +4 "$work/cross/read.txt")
diff -u <(tail -n +4 "$tx/cross/results.txt") <(tail -n +4 "$work/cross/return/results.txt")
echo 'PASS cross'
python3 "$reports/kod-policy-20261230/proof.py" "$top" > "$work/kod.txt"
diff -u "$reports/kod-policy-20261230/proof.txt" "$work/kod.txt"
echo 'PASS kod'
python3 "$tx/hold/check.py" "$top" "$full" "$plain" "$work/hold" > "$work/hold.txt"
diff -u "$tx/hold/results.txt" "$work/hold.txt"
echo 'PASS hold'
