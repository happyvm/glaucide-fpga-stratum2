#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
ulimit -c 0
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
here=$(dirname "$(realpath "$0")")
original=$here/../tx-guard-20261230
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export TMPDIR="$work"
for top in "$compact" "$sfd"; do
    python3 "$original/calendar/replay.py" "$top" | diff -u "$original/calendar/after.csv" -
done
bash "$original/proof/run.sh" "$compact" "$work/deadline" >"$work/deadline.log"
python3 "$here/prove.py" "$compact" "$sfd" "$work"
bash "$here/build.sh" "$compact" "$work/compact"
bash "$here/build.sh" "$sfd" "$work/sfd"
python3 "$here/replay.py" "$work" >"$work/measure.csv"
diff -u "$here/measure.csv" "$work/measure.csv"
python3 "$here/summary.py" "$compact" "$sfd" "$work" >"$work/results.txt"
diff -u "$here/results.txt" "$work/results.txt"
