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
  iverilog -V 2>&1 | sed -n '1p'
  yosys -V
  sby --version
  z3 --version
  sha256sum "$compact" "$sfd" | awk 'NR==1 {print "compact", $1} NR==2 {print "SFD", $1}'
  python3 -u "$here/prove.py" "$compact" "$sfd" "$work/proof"
  python3 -u "$here/windows.py" "$compact" "$sfd" "$work/router" "$work/windows.csv"
  bash "$here/build.sh" "$compact" "$work/compact"
  bash "$here/build.sh" "$sfd" "$work/sfd"
  python3 -u "$here/replay.py" "$work/compact" "$work/sfd" > "$work/jobs"
  python3 "$here/analyse.py" "$work/compact" "$work/sfd" "$work/tables"
} | tee "$work/results.txt"
cmp "$here/windows.csv" "$work/windows.csv"
for table in cases echo; do
  cmp "$here/$table.csv" "$work/tables/$table.csv"
done
