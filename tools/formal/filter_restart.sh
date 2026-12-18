#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# A soft reset clears registers, but not the distributed filter memories.
# Verify the first event for any one peer with arbitrary prior memory contents.
set -euo pipefail
rtl=${1:?expected a split-clock arty_top.v}
work=$(mktemp -d)
trap 'rm -f "$work"/filter.{v,ys,log}; rmdir "$work"' EXIT
sed -n '/^module arty_top_core_sync_engine_filter(/,/^endmodule$/p' "$rtl" |
    sed '/^endmodule$/d' > "$work/filter.v"
cd "$work"
cat >>filter.v <<'EOF'
    // Independent event choice: a sample wins a simultaneous miss.
    wire event_in = (st == 0) && (samples_valid || miss_valid);
    wire [1:0] which = samples_valid ? samples_data[363:362] : miss_data;
    wire [3:0] mask = 4'b0001 << which;
    reg [3:0] expected;
    reg check_peer, new_sample, new_epoch, accepted;
    reg [1:0] peer;
    reg [105:0] header;
    always @(posedge clk_sync) begin
        expected <= rst_sync ? 0 : (initialized | (event_in ? mask : 4'b0));
        check_peer <= !rst_sync && event_in && !(initialized & mask);
        peer <= which;
        accepted <= samples_valid && !circular;
        new_sample <= samples_valid;
        new_epoch <= samples_valid && samples_data[364];
        header <= samples_data[105:0];
    end
    (* keep *) wire ok = initialized == expected &&
        (!check_peer || (cp == peer && !p_hv[peer] &&
         p_reach[peer] == {7'b0,accepted} && rm == {7'b0,accepted} &&
         p_epoch[peer] == new_epoch && p_meta[peer] == (new_sample ? header : 106'b0)));
endmodule
EOF
cat >filter.ys <<'EOF'
read_verilog -noautowire filter.v
hierarchy -top arty_top_core_sync_engine_filter
proc
memory_map
delete -output o:*
# Check every control state. Allow both loop detection outcomes.
cutpoint w:st w:circular
setattr -unset init w:*
opt_clean -purge
opt -full
sat -verify -timeout 60 -seq 2 -prove-skip 1 -prove ok 1 -show rst_sync,st,samples_valid,miss_valid,initialized,which,ok
EOF
if ! yosys -s filter.ys >filter.log 2>&1; then
    tail -28 filter.log
    exit 1
fi
grep -q 'SAT proof finished - no model found: SUCCESS' filter.log
echo "PASS: reset, mask updates, first sample or miss with arbitrary retained filter RAM"
