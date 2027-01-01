#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
umask 077
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
here=$(dirname "$(realpath "$0")")
reports=$(realpath "$here/../..")
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export TMPDIR="$work"
python3 "$here/prove.py" "$compact" "$work/compact"
python3 "$here/prove.py" "$sfd" "$work/sfd" admin client server
bash "$reports/discipline-20261230/proof/tagged.sh" "$compact" "$work/tagged" >"$work/tagged.log"
python3 "$reports/retry-20261231/panic.py" "$sfd" "$work/panic" >"$work/panic.log"
python3 "$here/audit.py" "$compact" "$sfd" "$work" | tee "$work/results.txt"
