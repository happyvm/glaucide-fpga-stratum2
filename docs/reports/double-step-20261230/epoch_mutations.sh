#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Optional controls. Use the proof directory printed by epoch.sh.
set -euo pipefail
proof=$(realpath "${1:?expected proof directory from epoch.sh}")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/double-step-mutations.XXXXXXXX")
echo "Mutation directory $work"
for unit in status server; do
    grep -q '^PASS ' "$proof/${unit}_prove/status"
done

mutate() (
    name=$1
    source=$2
    mkdir "$work/$name"
    cd "$work/$name"
    if [[ $source == server.sv ]]; then
        config=epoch.sby
        monitor=server.sv
    else
        config=epoch_status.sby
        monitor=epoch_status.sv
        cp "$proof"/sync_*.v "$proof/$monitor" .
    fi
    sed "$3" "$proof/$source" > "$source"
    if cmp -s "$proof/$source" "$source"; then
        echo "$name did not modify $source" >&2
        exit 1
    fi
    # Keep the original DUT abstraction and monitor. Ask for a short
    # counterexample at the intended assertion, not just a nonzero exit.
    sed -e 's/^prove: mode prove$/prove: mode bmc\nprove: depth 13/' \
        -e '/^prove: aigsmt/d' -e 's/^prove: abc pdr$/prove: smtbmc z3/' \
        "$here/$config" > mutation.sby
    rc=0
    sby -d result mutation.sby prove > run.log 2>&1 || rc=$?
    line=$(grep -nF "$4" "$monitor" | cut -d: -f1)
    if [[ $rc != 2 ]] || ! grep -q '^FAIL ' result/status ||
       ! grep 'failed assertion' run.log | grep -Fq "at $monitor:$line."; then
        tail -n 15 run.log >&2
        exit 1
    fi
    echo "$name detected at $monitor:$line"
)

mutate stored_parity sync_engine_state.v \
    '/assign in_epoch =/s/stored_epoch == epoch/stored_epoch[0] == epoch[0]/' \
    'if (stale[2]) assert'
mutate early_tag sync_status_send.v \
    '/assign out_data =/s/epochs\[5:4\]/epochs[3:2]/' \
    'if (sending && send_ready) assert'
mutate receive_parity sync_status_receive.v \
    '/assign current =/s/epoch == time_rw\[1:0\]/epoch[0] == time_rw[0]/' \
    'else assert (!out_sy'
mutate metadata_parity server.sv \
    '/assign wrong_epoch =/s/epoch != (pick6 ? meta6_data\[1:0\] : meta4_data\[1:0\])/epoch[0] != (pick6 ? meta6_data[0] : meta4_data[0])/' \
    'if (done && (ref_stale || differs)) assert'
