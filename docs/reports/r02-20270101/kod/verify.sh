#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
ulimit -c 0
unset PYTHONOPTIMIZE
export PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$PWD:$PWD/tools:$PWD/tools/golden:${PYTHONPATH:-}"
d=$(dirname "$(realpath "$0")")
r=$(realpath "$d/../..")
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export TMPDIR="$work"
if [[ -n ${4:-} ]]; then
    python3 "$d/single.py" "$4" --baseline > "$work/before.csv"
    cmp "$d/before.csv" "$work/before.csv"
fi
for profile in compact sfd; do
    top=$compact
    if [[ $profile == sfd ]]; then top=$sfd; fi
    python3 "$d/proof.py" "$top" "$work/proof-$profile" > "$work/$profile.proof"
    python3 "$d/single.py" "$top" > "$work/$profile.single"
    cmp "$work/$profile.single" "$d/after.csv"
    python3 "$r/discipline-20261230/loss/producer.py" "$top" > "$work/$profile.producer"
    cmp "$work/$profile.producer" "$r/discipline-20261230/loss/producer.csv"
    python3 "$d/build.py" "$top" "$work/$profile"
    python3 "$d/run.py" "$work/$profile" > "$work/$profile/run.log"
done
cmp "$work/compact.proof" "$work/sfd.proof"
python3 "$d/check.py" "$work/compact" "$work/sfd" > "$work/cases.csv"
cmp "$work/cases.csv" "$d/cases.csv"
python3 "$r/s01-ntp-20270101/group.py" "$compact" "$sfd" "$work/group" > "$work/group.txt"
{
    sha256sum "$compact" "$sfd" | awk 'NR==1 {print "compact", $1} NR==2 {print "sfd", $1}'
    python3 "$d/budget.py" "$compact" "$sfd"
    cat "$work/compact.proof"
    cat "$work/group.txt"
} | tee "$work/results.txt"
