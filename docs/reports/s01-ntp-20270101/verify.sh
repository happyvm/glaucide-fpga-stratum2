#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
here=$(dirname "$(realpath "$0")")
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
{
    sby --version
    yosys -V
    z3 --version
    verilator --version
    python3 --version
    sha256sum "$compact" "$sfd" | awk 'NR==1 {print "compact", $1} NR==2 {print "sfd", $1}'
    for bench in path queues tail group; do
        echo "[$bench]"
        python3 "$here/$bench.py" "$compact" "$sfd" "$work/$bench"
    done
    python3 "$here/budget.py" >"$work/bounds.csv"
    cmp "$work/bounds.csv" "$here/bounds.csv"
    echo "bounds PASS"
    if [[ -n ${4:-} ]]; then
        traces=$(realpath "$4")
    else
        traces=$work/sim
        bash "$here/run.sh" "$compact" "$sfd" "$traces"
    fi
    python3 "$here/measure.py" "$traces" "$work"
    for table in polls maxima longest; do
        cmp "$here/$table.csv" "$work/$table.csv"
    done
    echo "measure PASS"
} | tee "$work/results.txt"
