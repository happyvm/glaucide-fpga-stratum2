#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
d=$(dirname "$(realpath "$0")")
work=$(realpath -m "${3:?expected fresh work directory}")
export PYTHONDONTWRITEBYTECODE=1
python3 "$d/prepare.py" "$work"
bash "$work/docs/reports/tx-guard-20261230/replay.sh" "$1" "$2" "$work/jobs"
