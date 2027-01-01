#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
{
    sby --version
    yosys -V
    z3 --version
    iverilog -V 2>/dev/null | sed -n '1p'
    python3 "$here/prove.py" "$compact" "$sfd" "$work/proof"
    python3 "$here/../p02-retire-20261231/delivery.py" "$compact" "$sfd" "$work/return"
    python3 -u "$here/window.py" "$compact" "$sfd" "$work/route"
} | tee "$work/results.txt"
python3 "$here/bounds.py" > "$work/bounds.csv"
python3 "$here/trial.py" "$sfd" "$work/replay"
python3 "$here/check.py" "$work/replay" > "$work/phases.csv"
cp "$work/replay/classes.csv" "$work/classes.csv"
for name in bounds.csv classes.csv phases.csv; do
    cmp "$work/$name" "$here/$name"
done
