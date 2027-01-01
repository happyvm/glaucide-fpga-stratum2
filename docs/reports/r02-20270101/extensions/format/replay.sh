#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(realpath "$(dirname "$0")")
root=$(realpath "$here/../../../../..")
work=$(mktemp -d "${TMPDIR:-$root/out}/x1-format.XXXXXXXX")
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
printf 'X1 %s\n' "$work" >&2
python3 "$here/../../../store-20261231/extensions.py" "$1" "$3" "$work/stages" \
    | diff -u "$here/../../extensions.txt" -
python3 "$here/prove.py" "$1" "$2" "$work/induction" \
    | diff -u "$here/results.txt" -
