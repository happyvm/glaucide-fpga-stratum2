#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected compact split top}")
work=$(realpath -m "${2:?expected fresh work directory}")
export PYTHONDONTWRITEBYTECODE=1
python3 "$d/../../tx-launch-20261230/prepare.py" "$work"
r="$work/docs/reports"
s="$r/tx-latency-20261230"
python3 "$d/offers.py" "$s/up/collision.py"
python3 "$s/mix/mix.py" "$top" "$work/mix" --max-error-ns 100 > "$work/mix.csv"
python3 "$s/mix/drift.py" "$top" "$work/drift" --period 40004 40000 39996 > "$work/drift.csv"
python3 "$s/up/collision.py" "$top" "$work/up" --max-error-ns 100 > "$work/up.csv"
python3 "$s/up/collision.py" "$top" "$work/edge" --cases edge --max-error-ns 100 > "$work/edge.csv"
python3 "$s/up/collision.py" "$top" "$work/shift" --phase 19 --cases overtake --max-error-ns 100 > "$work/shift.csv"
python3 "$r/audit-20261230/tx_matrix.py" --grants > "$work/grants.csv"
