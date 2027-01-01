#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../..")
work=$(mktemp -d "$root/out/r02-x12-mii.XXXXXXXX")
printf 'MII %s\n' "$work" >&2
export TMPDIR="$work" PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$root:$root/tools:$root/tools/golden:${PYTHONPATH:-}"
bash "$here/build.sh" "$(realpath "$1")" "$work/compact"
bash "$here/build.sh" "$(realpath "$2")" "$work/sfd"
bash "$here/build.sh" "$(realpath "$3")" "$work/plain"
python3 "$here/verify.py" "$work" | diff -u "$here/results.csv" -
