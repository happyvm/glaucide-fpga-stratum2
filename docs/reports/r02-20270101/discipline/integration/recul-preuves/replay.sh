#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# From the repository root with COMPACT and SFD pointing to the generated tops.
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
reports=$(realpath "$here/../../../..")
work=$(mktemp -d "$PWD/out/d1-recul.XXXXXXXX")
export TMPDIR="$work"
python3 -B "$here/prove.py" "$COMPACT" "$SFD" "$work/server" > "$work/results.txt"
python3 -B "$reports/tx-accuracy-20261230/queue/run.py" "$COMPACT" "$work/store" \
    --mutations | grep -v '^ ' > "$work/store.txt"
prev="$reports/tx-deadline-20261230"
python3 -B "$prev/read/run.py" "$COMPACT" "$work/head" > "$work/read.txt"
python3 -B "$prev/cross/replay.py" "$COMPACT" "$work/return" --decision missed --only cross
python3 -B - "$prev/cross/replay.py" "$work/return/cross" > "$work/cross.txt" <<'PY'
from pathlib import Path
import runpy
import sys
results = runpy.run_path(sys.argv[1])["counters"](Path(sys.argv[2]), 13, 7, 2)
print(*results, sep="\n")
PY
for name in results store read cross
do
    diff -u "$here/$name.txt" "$work/$name.txt"
done
