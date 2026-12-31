#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Run each proof even if an independent job fails. Preserve every log.
set -euo pipefail
cd "$(dirname "$0")/../../.."
top=$(realpath "${1:?expected generated arty_top.v}")
generator=$(realpath "${2:?expected formal_gen}")
work=$(realpath -m "${3:?expected output directory}")
mkdir "$work"
error=0
for unit in arty_channel arty_event_channel arty_metadata_chain selection_metadata tx_cookie event_cross filter_client filter_restart selected_stages t3_filter_math; do
    args=("$top")
    case "$unit" in
        selection_metadata) args=("$generator");;
        arty_metadata_chain|event_cross) args+=("$work/$unit");;
    esac
    if bash "tools/formal/$unit.sh" "${args[@]}" >"$work/$unit.log" 2>&1; then
        echo "PASS $unit"
    else
        echo "FAIL $unit"
        error=1
    fi
done
exit "$error"
