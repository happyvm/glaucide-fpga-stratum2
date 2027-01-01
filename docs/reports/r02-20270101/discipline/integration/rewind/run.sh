#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Arguments are the compact and diagnostic generated Verilog files.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
root=$(realpath "$here/../../../../../..")
mkdir -p "$root/out"
work=$(mktemp -d "$root/out/d1-rewind.XXXXXXXX")
echo "Workspace $work" >&2
export PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$root:$root/tools:$root/tools/golden"
bash "$here/build.sh" "$1" "$work/compact"
bash "$here/build.sh" "$2" "$work/sfd"
python3 "$here/verify.py" "$work"
diff -u "$here/results.csv" "$work/results.csv"
