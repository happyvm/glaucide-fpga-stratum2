#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
export PYTHONDONTWRITEBYTECODE=1
d=$(dirname "$(realpath "$0")")
root=$(realpath -m "${2:?fresh scratch folder}")
e="$d/../../tx-expiry-20261230"
python3 "$d/../../tx-launch-20261230/prepare.py" "$root"
r="$root/docs/reports"
top="$root/observe.v"
python3 "$d/observe.py" "$1" "$top"
python3 "$r/tx-guard-20261230/entry.py" "$top" "$root/entry" | diff -u "$r/tx-guard-20261230/entry.csv" -
python3 "$e/queue/backlog.py" "$top" "$root/load" --thresholds 0 | diff -u "$e/queue/feedback.csv" -
python3 "$r/tx-latency-20261230/mix/mix.py" "$top" "$root/mix" --max-error-ns 100 | diff -u "$d/../traffic/mix.csv" - || exit 1
