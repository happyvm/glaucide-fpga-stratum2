#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Compact then SFD. Select witness (current) or initial, precise, renew (historical).
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
mkdir -p "$root/out"
work=$(mktemp -d "$root/out/d1-replay.XXXXXXXX")
echo "Workspace $work" >&2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden"
bash "$here/build.sh" "$1" "$work/compact"
bash "$here/build.sh" "$2" "$work/sfd"
case "${3:-witness}" in
    initial)
        python3 "$here/verify.py" "$work" "$work/results.csv" initial
        diff -u "$here/results.csv" "$work/results.csv"
        ;;
    precise|renew|witness)
        boundary=renew
        if [[ ${3:-renew} == precise ]]; then boundary=exact; fi
        for scenario in precise late "$boundary"; do
            python3 "$here/verify.py" "$work" "$work/$scenario.csv" "$scenario" "${3:-witness}"
            diff -u "$here/$scenario.csv" "$work/$scenario.csv"
        done
        ;;
    *) exit 2 ;;
esac
