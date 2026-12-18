#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Check the actual selection and servo control paths, then the 494-bit
# registered stage. No arithmetic results or real packet traces are assumed.
set -euo pipefail
rtl=${1:?expected default split-clock arty_top.v}
work=$(mktemp -d)
trap 'rm -f "$work"/{selection,servo,state,stage}.v "$work"/check.{ys,log}; rmdir "$work"' EXIT
for unit in selection servo state; do
    sed -n "/^module arty_top_core_sync_engine_${unit}(/,/^endmodule$/p" "$rtl" > "$work/$unit.v"
done
test "$(grep -c '^  arty_top_txhdl_chan_selected #(.W(494)) ' "$rtl")" -eq 3
sed -n '/^module arty_top_txhdl_chan_selected #(/,/^endmodule$/p' "$rtl" > "$work/stage.v"
cd "$work"
cat >>stage.v <<'EOF'
module check(input clk, rst, offer, take, input [493:0] data, output ok);
    wire ready, present;
    wire [493:0] got;
    arty_top_txhdl_chan_selected #(.W(494)) dut(clk,rst,data,offer,ready,got,present,take);
    // Reference queue. If occupied, only a pop makes room for a push.
    reg full = 0;
    reg [493:0] word = 0;
    wire room = !full || take;
    always @(posedge clk) begin
        if (rst) begin
            full <= 0;
            word <= 0;
        end else if (offer && room) begin
            full <= 1;
            word <= data;
        end else if (take) begin
            full <= 0;
            word <= 0;
        end
    end
    assign ok = (room == ready) && (full == present) && (word == got);
endmodule
EOF
cat >check.ys <<'EOF'
read_verilog -noautowire stage.v
prep -top check -flatten
sat -verify -tempinduct -maxsteps 3 -timeout 60 -prove ok 1

# Remove initial values. Each query starts with arbitrary registers.
# Reset and an accepted result both return selection to idle. While idle,
# waiting for a statistic can only delay the next computation. Once one
# arrives, there is no output for cycles 0..166, even for an invalid result.
design -reset
read_verilog -noautowire selection.v
hierarchy -top arty_top_core_sync_engine_selection
proc
memory_map
delete -output w:selected_data
# Make the clustering decisions and intersection bounds nondeterministic.
# Retain the actual phase, loop counters and comparator pipeline.
cutpoint w:all4 w:sv_i w:success w:gate w:hk0 w:hk1 w:lk0 w:lk1
setattr -unset init w:*
opt_clean -purge
opt -full
sat -verify -seq 2 -set-at 1 selected_valid 1 -prove-skip 1 -prove st 0
sat -verify -seq 2 -set-at 1 rst_sync 1 -prove-skip 1 -prove st 0
sat -verify -seq 2 -set-at 1 st 0 -set-at 1 stats_valid 0 -prove-skip 1 -prove st 0
sat -verify -seq 1 -set st 0 -prove selected_valid 0
sat -verify -timeout 90 -seq 167 -set-at 1 st 0 -set-at 1 stats_valid 1 -set rst_sync 0 -prove selected_valid 0

# SyncState always consumes. The servo always accepts in IDLE and returns
# there within 61 cycles of consuming, for every poll input. The branch
# predicates may vary freely but starting work still requires a pop.
design -reset
read_verilog -noautowire state.v
hierarchy -top arty_top_core_sync_engine_state
proc
delete -output o:* w:sel_ready %d
opt_clean -purge
opt -full
sat -verify -set sel_valid 1 -prove sel_ready 1

design -reset
read_verilog -noautowire servo.v
hierarchy -top arty_top_core_sync_engine_servo
proc
delete -output o:* w:sel_ready %d
cutpoint w:fresh w:big w:spk w:huge w:el_so w:slw w:sp w:s_sync w:s_freq w:nset
setattr -unset init w:*
opt_clean -purge
opt -full
sat -verify -seq 2 -set-at 1 rst_sync 1 -prove-skip 1 -prove ph 0
sat -verify -seq 2 -set-at 1 ph 0 -set-at 1 sel_valid 0 -prove-skip 1 -prove ph 0
sat -verify -seq 1 -set ph 0 -set sel_valid 1 -prove sel_ready 1
sat -verify -timeout 60 -seq 62 -set-at 1 ph 0 -set sel_valid 0 -set-at 1 sel_valid 1 -prove-skip 61 -prove ph 0
EOF
if ! yosys -s check.ys >check.log 2>&1; then
    tail -40 check.log
    exit 1
fi
grep -q 'Induction step proven: SUCCESS' check.log
test "$(grep -c 'SAT proof finished - no model found: SUCCESS' check.log)" -eq 10
echo "PASS: one-slot induction, selection spacing >=168 cycles, servo idle by 61, state always ready"
