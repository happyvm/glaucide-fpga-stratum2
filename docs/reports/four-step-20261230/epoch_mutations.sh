#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Optional controls. Use the proof directory printed by epoch.sh.
set -euo pipefail
proof=$(realpath "${1:?expected proof directory from epoch.sh}")
here=$(cd "$(dirname "$0")" && pwd)
work=$(mktemp -d "${TMPDIR:-/tmp}/four-step-mutations.XXXXXXXX")
echo "Mutation directory $work"
for unit in status server counter; do
    grep -q '^PASS ' "$proof/${unit}_prove/status"
done

mutate() (
    name=$1
    source=$2
    depth=${5:-13}
    mkdir "$work/$name"
    cd "$work/$name"
    task=prove
    if [[ $source == counter.sv ]]; then
        config=epoch_counter.sby
        monitor=counter.sv
        # The near task releases only the initial counter value. This
        # checks the second carry in one step instead of 65536 steps.
        task=near
    elif [[ $source == server.sv ]]; then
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
    sed -e "s/^prove: mode prove$/prove: mode bmc\\nprove: depth $depth/" \
        -e '/^prove: aigsmt/d' -e 's/^prove: abc pdr$/prove: smtbmc z3/' \
        -e 's/^near: mode cover$/near: mode bmc/' \
        "$here/$config" > mutation.sby
    rc=0
    sby -d result mutation.sby "$task" > run.log 2>&1 || rc=$?
    line=$(grep -nF "$4" "$monitor" | cut -d: -f1)
    if [[ $rc != 2 ]] || ! grep -q '^FAIL ' result/status ||
       ! grep 'failed assertion' run.log | grep -Fq "at $monitor:$line."; then
        tail -n 15 run.log >&2
        exit 1
    fi
    echo "$name detected at $monitor:$line"
)

mutate stored_low_two sync_engine_state.v \
    '/assign in_epoch =/s/stored_epoch == epoch/stored_epoch[1:0] == epoch[1:0]/' \
    'if (stale[2]) assert'
mutate early_tag sync_status_send.v \
    '/assign out_data =/s/epochs\[47:32\]/epochs[31:16]/' \
    'if (sending && send_ready) assert'
mutate receive_low_two sync_status_receive.v \
    '/assign current =/s/epoch == epoch_w/epoch[1:0] == epoch_w[1:0]/' \
    'else assert (!out_sy'
mutate metadata_low_two server.sv \
    '/assign wrong_epoch =/s/epoch != (pick6 ? meta6_data\[15:0\] : meta4_data\[15:0\])/epoch[1:0] != (pick6 ? meta6_data[1:0] : meta4_data[1:0])/' \
    'if (done && (ref_stale || differs)) assert'
mutate lost_exhaustion counter.sv \
    "/assign epoch_w =/s/16'b1000000000000000/16'b0000000000000000/" \
    'assert (exhausted =='
mutate accept_exhausted server.sv \
    "/assign exhausted =/s/= .*;/= 1'b0;/" \
    'if (done && (ref_stale || differs)) assert'
mutate step_low_two server.sv \
    '/assign clock_step =/s/epoch != last_epoch/epoch[1:0] != last_epoch[1:0]/' \
    'if (done && (ref_stale || differs)) assert'

if grep -Fq 'define EPOCH_TX_GUARD' "$proof/server.sv"; then
    mutate mask_guard_on_step sync_status_receive.v \
        "/assign guard =/s/8'b00100000/8'b00000000/" \
        'assert (out_st[5] == held[5])'
    mutate ignore_guard_at_metadata server.sv \
        '/rx_stale <= (take_m ?/s/(wrong_epoch | tx_guard)/wrong_epoch/' \
        'if (done && guard_seen) assert'
    # A complete request and reply need more than the default 13 cycles.
    mutate ignore_guard_on_last server.sv \
        '/assign abort =/s/(abort_reply | tx_guard)/abort_reply/' \
        'if (end_word && guard_seen) assert' 24
    mutate forget_guard_after_t3 server.sv \
        '/if (((send_o & at40) | tx_guard))/s/ | tx_guard//' \
        'if (end_word && guard_seen) assert' 24
fi
