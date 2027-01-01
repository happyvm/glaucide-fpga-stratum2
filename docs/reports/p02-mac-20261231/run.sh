#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Inputs are generated Verilog files. No Vivado, PHY or board connection.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd)
reports=$(dirname "$here")
compact=$(realpath "$1")
sfd=$(realpath "$2")
work=$(realpath -m "$3")
mkdir "$work"
export PYTHONDONTWRITEBYTECODE=1
unset PYTHONOPTIMIZE
python3 "$here/formal.py" "$sfd" "$work/path" | tee "$work/path.log"
python3 "$here/ring.py" "$compact" "$work/queue" | tee "$work/queue.log"
for task in store cross continuity drain feedback ethernet channels; do
    python3 "$reports/store-20261231/$task.py" "$compact" "$work/$task" > "$work/$task.log"
done
python3 "$reports/retry-20261231/ip.py" "$compact" "$work/ip" > "$work/ip.log"
python3 "$reports/xleave-20261230/return/prove.py" "$compact" --mutations > "$work/return.log"
for task in tail capture; do
    python3 "$reports/tx-expiry-20261230/store/replay.py" "$compact" "$work/$task" --only "$task"
done
python3 "$here/replay.py" "$sfd" "$work/mii" > "$work/mii.csv"
python3 "$here/verify.py" "$compact" "$sfd" "$work/mii" "$work/mii.csv"
