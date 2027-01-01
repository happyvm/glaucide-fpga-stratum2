#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Two existing split RTL images, one new private directory.
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
here=$(dirname "$(realpath "$0")")
reports=$(dirname "$here")
root=$(realpath "$reports/../..")
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export TMPDIR="$work"
cd "$root"
job() {
    local label=$1
    shift
    if "$@" > "$work/$label.log" 2>&1; then
        echo "PASS $label"
    else
        echo "FAIL $label"
        return 1
    fi
}
q="$reports/qualification-20261231"
d="$reports/discipline-20261230/proof"
job bucket python3 "$q/bucket.py" "$compact" "$work/bucket"
job commands python3 "$q/commands.py" "$sfd"
job alarm python3 "$reports/offline-20261231/alarm.py" "$sfd"
job panic python3 "$reports/retry-20261231/panic.py" "$sfd" "$work/panic"
job generation python3 "$reports/upstream-step-20261230/check.py" "$sfd" --mutations
job math bash tools/formal/t3_filter_math.sh "$sfd"
job tagged bash "$d/tagged.sh" "$sfd" "$work/tagged"
job notice python3 "$d/notice.py" "$sfd" "$work/notice"
job focused python3 "$here/focused.py" "$sfd" "$work/focused"
job measure python3 "$here/measure.py" "$sfd" "$work/measure"
job witness python3 "$here/witness.py" "$sfd" "$work/witness"
for name in client client_cover server selection filter; do
    job "$name" python3 "$here/profile.py" "$sfd" "$work/$name" "$name"
done
job decision python3 "$q/limit.py" "$sfd"
job restart bash tools/formal/filter_restart.sh "$sfd"
job ageing bash tools/formal/filter_client.sh "$sfd"
job clock python3 "$here/clock.py" "$sfd" "$work/clock"
job negative python3 "$here/negative.py" "$work"
job rx python3 "$reports/cdc-20261230/rx/prove.py" "$sfd" --mutations
job header python3 "$here/header.py" "$sfd" "$work/header"
job threshold python3 "$here/threshold.py" "$sfd" "$work/threshold"
cache="$reports/p02-cache-20261231"
job cache python3 "$cache/prove.py" "$sfd" "$work/cache"
job cache_bench python3 "$cache/sim.py" "$sfd" "$work/cache_bench"
