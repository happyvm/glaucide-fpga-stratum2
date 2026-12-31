#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run only on a temporary, instrumented model produced by feedback.py.
set -euo pipefail
d=$(dirname "$(realpath "$0")")
top=$(realpath "${1:?expected simulation copy}")
work=$(realpath -m "${2:?expected fresh work directory}")
export PYTHONDONTWRITEBYTECODE=1
python3 "$d/../../tx-launch-20261230/prepare.py" "$work"
s="$work/docs/reports/tx-latency-20261230"
python3 "$s/mix/mix.py" "$top" "$work/mix" > "$work/mix.csv"
python3 "$s/up/collision.py" "$top" "$work/up" > "$work/up.csv"
python3 "$d/edge.py" "$s/up/collision.py" "$top" "$work/trial-edge.v"
python3 "$s/up/collision.py" "$work/trial-edge.v" "$work/edge" --cases edge > "$work/edge.csv"
python3 "$s/up/collision.py" "$top" "$work/shift" --phase 19 --cases overtake > "$work/shift.csv"
