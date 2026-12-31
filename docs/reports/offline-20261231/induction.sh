#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
set -euo pipefail
cd "$(dirname "$0")/../../.."
export FORMAL_GENERATOR
FORMAL_GENERATOR=$(realpath "${1:?expected formal_gen}")
export FORMAL_WORK_DIR
FORMAL_WORK_DIR=$(realpath -m "${2:?expected fresh work directory}")
export FORMAL_STATIC_PEER_IDS=1
mkdir "$FORMAL_WORK_DIR"
for unit in clock_filter servo servo_thresholds sync_state selection disciplined_clock root_distance_equiv csum16_equiv pack32 tx_path; do
    depth=3
    mode=prove
    case "$unit" in
        selection) depth=5;;
        pack32) mode=pdr;;
        tx_path) mode=bmc; depth=13;;
    esac
    bash tools/formal/prove.sh "$unit" "$mode" "$depth" > "$FORMAL_WORK_DIR/$unit.log" 2>&1
    grep -q 'DONE (PASS, rc=0)' "$FORMAL_WORK_DIR/$unit.log"
    echo "PASS $unit $mode"
done
