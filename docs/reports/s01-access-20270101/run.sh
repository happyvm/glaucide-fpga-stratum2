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
  sha256sum "$compact" "$sfd" | awk 'NR==1 {print "compact", $1} NR==2 {print "SFD", $1}'
  python3 "$here/../tx-admission-20261230/proof/run.py" "$compact" "$work/router" --same "$sfd"
  for profile in compact sfd; do
    echo "$profile"
    rtl=${!profile}
    python3 "$here/../retry-20261231/arbiter.py" "$rtl" "$work/arb-$profile"
    python3 "$here/prove.py" "$rtl" "$work/proof-$profile"
    bash "$here/build.sh" "$rtl" "$work/$profile"
    python3 "$here/cases.py" "$work/$profile" >"$work/jobs-$profile"
  done
  cmp "$work/jobs-compact" "$work/jobs-sfd"
  python3 "$here/analyze.py" "$work/compact" "$work/sfd" "$work/cases.csv"
} | tee "$work/results.txt"
cmp "$here/cases.csv" "$work/cases.csv"
