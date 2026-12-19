#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Reuse existing Rust integration tests and replay their observed waveforms.
set -euo pipefail
cd "$(dirname "$0")/../.."
root=$PWD
mkdir -p "$root/out/cosim"
work=$(mktemp -d "$root/out/cosim/run.XXXXXXXX")
tool_target=${COSIM_TOOL_TARGET_DIR:-$root/out/cosim/tool-target}
mkdir -p "$tool_target"
tool_target=$(cd "$tool_target" && pwd)
cargo build --locked --release --manifest-path tools/cargo/fst2tb/Cargo.toml --target-dir "$tool_target"
fst2tb=$tool_target/release/fst2tb
cases=(
    crc32:check_string_value
    crc32:frame_without_fcs_has_its_crc_and_no_residue
    crc32:frame_with_fcs_has_residue
    crc32:consecutive_frames_are_independent
    sync_state:reset_is_unsynchronised
    sync_state:synchronises_on_a_valid_selected
    sync_state:rfc5905_s7_3_current_sync_state_suppresses_leap_warnings
    sync_state:an_unusable_selected_clears_sync_and_keeps_the_held_values
    sync_state:transient_loss_of_selection_between_peer_updates_preserves_sync
    sync_state:selection_grace_expires_without_a_new_majority_and_cannot_be_renewed
    sync_state:discipline_loss_or_epoch_change_bypasses_selection_grace
    sync_state:servo_not_synced_is_unsynchronised
    sync_state:timeout_without_update
    sync_state:rfc5905_s7_3_reselection_cannot_postpone_expiry_across_an_era
    sync_state:clock_step_blocks_delayed_selections_and_preserves_the_new_deadline
    sync_state:the_pipeline_depth
)
if (( $# )); then cases=("$@"); fi
printf 'suite,test,result\n' > "$work/results.csv"
failed=0
for case in "${cases[@]}"; do
    suite=${case%%:*}
    test_name=${case#*:}
    dir=$work/$suite/$test_name
    mkdir -p "$dir"
    echo "$suite::$test_name"
    if GLAUCIDE_COSIM_DIR="$dir" cargo test --locked -p ntp_fpga --test "$suite" "$test_name" -- --exact > "$dir/rust.log" 2>&1 &&
        grep -q '1 passed; 0 failed' "$dir/rust.log" &&
        test -s "$dir/trace.fst" && test -s "$dir/dut.v" && test -s "$dir/dut.ports" &&
        (cd "$dir" && "$fst2tb" trace.fst dut.ports dut dut --verilog vectors.hex vectors.hex > tb.v 2>generator.log &&
            iverilog -g2012 -s dut_tb -o sim dut.v tb.v > compile.log 2>&1); then
        if (cd "$dir" && vvp sim > replay.log 2>&1 && grep -q 'the lowering agrees with the trace' replay.log); then
            result=PASS
        elif (cd "$dir" && python3 "$root/tools/cosim/qualify_ready.py" dut.ports tb.v transfer_tb.v > qualify.log 2>&1 &&
            iverilog -g2012 -s dut_tb -o transfer_sim dut.v transfer_tb.v > transfer_compile.log 2>&1 &&
            vvp transfer_sim > transfer_replay.log 2>&1 && grep -q 'the lowering agrees with the trace' transfer_replay.log); then
            result=PASS_IDLE_READY
        else
            result=FAIL
            failed=1
        fi
        echo "$result"
        printf '%s,%s,%s\n' "$suite" "$test_name" "$result" >> "$work/results.csv"
    else
        echo "FAIL (logs: $dir)"
        printf '%s,%s,FAIL\n' "$suite" "$test_name" >> "$work/results.csv"
        failed=1
    fi
done
cat "$work/results.csv"
echo "Artifacts: $work"
exit "$failed"
