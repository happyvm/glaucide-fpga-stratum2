#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
ulimit -c 0
here=$(cd "$(dirname "$0")" && pwd)
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
{
  verilator --version
  yosys -V
  sby --version
  z3 --version
  python3 -u "$here/prove.py" "$compact" "$sfd" "$work/proof"
  bash "$here/build.sh" "$compact" "$work/compact"
  bash "$here/build.sh" "$sfd" "$work/sfd"
  python3 "$here/replay.py" "$work/compact" "$work/sfd" > "$work/jobs"
  python3 "$here/measure.py" "$work/compact" "$work/sfd" "$work/tables"
} | tee "$work/results.txt"
for table in cases open edge; do
  cmp "$here/$table.csv" "$work/tables/$table.csv"
done
