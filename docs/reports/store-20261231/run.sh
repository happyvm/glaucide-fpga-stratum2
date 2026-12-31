#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
top=$(realpath "$1")
routed=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export PYTHONDONTWRITEBYTECODE=1
for proof in store cross continuity drain feedback channels ethernet producers descriptors receive classifiers destination; do
    python3 "$here/$proof.py" "$top" "$work/$proof"
done
python3 "$here/budget.py" | diff -u "$here/budget.csv" -
python3 "$here/extensions.py" "$top" "$(dirname "$top")/../plain/arty_top.v" "$work/extensions"
python3 "$here/full.py" "$top" "$routed" "$work/full" | diff -u "$here/full.csv" -
python3 "$here/wire.py" "$top" "$work/compact-wire" | diff -u "$here/wire.csv" -
python3 "$here/wire.py" "$routed" "$work/sfd-wire" | diff -u "$here/wire.csv" -
echo "PASS TX store, metadata, NTP extensions and MII"
