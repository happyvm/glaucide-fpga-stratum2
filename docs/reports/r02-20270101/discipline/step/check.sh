#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Arguments: generated Rust test directory, new output directory
set -euo pipefail
umask 077
here=$(dirname "$(realpath "$0")")
reports=$(realpath "$here/../../..")
src=$(realpath "$1")
work=$(realpath -m "$2")
mkdir "$work"
# The standalone lowering names its reset rst. Only the port name differs.
sed 's/\brst\b/rst_sync/g' "$src"/{servo,selection}.v >"$work/units.v"
bash "$reports/discipline-20261230/proof/tagged.sh" "$work/units.v" "$work/tagged" >"$work/tagged.log"
python3 "$here/../prove.py" "$work/units.v" "$work/baseline" recovery selection >"$work/previous.log"
python3 "$here/prove.py" "$work" >"$work/current.log"
grep -q 'successful proof by k-induction' "$work/tagged/servo/PASS"
echo "servo assertions $(grep -c '; yosys-smt2-assert ' "$work/tagged/servo/model/design_smt2.smt2")"
cat "$work/previous.log" "$work/current.log"
