#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/../../.."
export FORMAL_GENERATOR
FORMAL_GENERATOR=$(realpath "${1:?expected formal_gen}")
out=$(realpath -m "${2:?expected fresh work directory}")
mkdir "$out"
for unit in csum ipv4_tx ipv6_tx udp4_rx udp6_rx; do
    for task in prove cover; do
        depth=4
        if [[ $task == cover ]]; then depth=24; fi
        export FORMAL_WORK_DIR="$out/$task"
        bash tools/formal/prove.sh "$unit" "$task" "$depth" > "$out/$unit-$task.log" 2>&1
        grep -q 'DONE (PASS, rc=0)' "$out/$unit-$task.log"
        echo "$unit $task PASS"
    done
done
python3 "$(dirname "$0")/transport.py" "$out"
