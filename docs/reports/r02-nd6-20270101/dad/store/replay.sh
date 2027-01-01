#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
work=$(mktemp -d "$root/out/dad-store.XXXXXXXX")
printf 'SYS %s\n' "$work" >&2
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden:${PYTHONPATH:-}"
python3 "$here/prove.py" "$1" "$2" "$work/sys" | diff -u "$here/results.txt" -
python3 "$here/pins.py" "$1" "$2" "$work/pins" | diff -u "$here/pins.txt" -
