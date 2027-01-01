#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Two existing split RTL images and a fresh private output directory.
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
here=$(cd "$(dirname "$0")" && pwd)
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
python3 -u "$here/check.py" "$compact" "$sfd" "$work/wire" | tee "$work/wire.log"
for name in ethernet cross store continuity; do
    python3 "$here/../store-20261231/$name.py" "$compact" "$work/$name" > "$work/$name.log"
    echo "$name PASS"
done
