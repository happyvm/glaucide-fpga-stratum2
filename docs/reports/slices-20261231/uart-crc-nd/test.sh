#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
here=$(dirname "$(realpath "$0")")
cd "$here/../../../.."
work=$(realpath "${1:?trial}")
shift
export GLAUCIDE_COSIM_OUTPUT="$work/cosim" COSIM_TOOL_TARGET_DIR="$work/fst"
unset GLAUCIDE_COSIM_DIR
python3 "$here/tests.py" "$work" > "$work/tests.log" 2>&1 &
pid=$!
bash tools/cosim/run.sh --inventory "$work/manifest.jsonl" --jobs 3 --timeout 1200 "$@" >"$work/cosim.log" 2>&1
wait "$pid"
diff -u "$here/../filter/rust.csv" "$work/rust.csv"
