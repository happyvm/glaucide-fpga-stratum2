#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Usage: bash tools/formal/filter_client.sh out/opt-diagnostics/rtl/arty_top.v
# Check the actual arithmetic from the split-clock Verilog. Only the two
# relevant modules are read, so this needs no server key initialization.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -f "$work"/{units.v,filter_check.v,poll_check.v,check-logic.ys}; rmdir "$work"' EXIT
sed -n '/^module arty_top_core_sync_engine_filter(/,/^endmodule/p; /^module arty_top_core_client(/,/^endmodule/p' \
    "${1:?expected a split-clock arty_top.v}" > "$work/units.v"
cd "$work"

# Loop the encoded write data back to the read port, bypassing RAM addressing.
# The reference adds the full uncompressed value and the entire age term.
cat > filter_check.v <<'EOF'
module filter_check(input [63:0] raw, input [79:0] acc, output ok);
    wire [36:0] packed_in, effective;
    wire usable;
    arty_top_core_sync_engine_filter dut(
        .samples_data({131'd0,raw,170'd0}),
        .macc(acc), .packed_disp(packed_in), .dsp_j(packed_in),
        .eff_stored(effective), .eff_ok(usable)
    );
    wire [64:0] sum = {1'b0,raw} + acc[79:32];
    wire good = sum < (65'd1 << 36);
    assign ok = usable == good && effective == (good ? sum[36:0] : 37'h1000000000);
endmodule
EOF

# Drive arbitrary RATE exponents and scan slot. The reference uses the prior
# cycle's inputs and a direct threshold mask, independent of the decoder.
cat > poll_check.v <<'EOF'
module poll_check(input clk, input [7:0] poll, input [15:0] kx, input [1:0] slot, output ok);
    wire [16:0] mask;
    arty_top_core_client dut(.clk_net(clk),.rst_net(1'b0),.rst(1'b0),
        .poll_log2(poll), .ix(slot), .kx0(kx[3:0]), .kx1(kx[7:4]),
        .kx2(kx[11:8]), .kx3(kx[15:12]), .pt_s(mask));
    reg [7:0] prev;
    reg [15:0] prev_kx;
    always @(posedge clk) begin
        prev <= poll < 4 ? 4 : poll > 17 ? 17 : poll;
        prev_kx <= kx;
    end
    wire [3:0] rate = prev_kx[slot*4+:4];
    wire [7:0] exponent = prev > rate ? prev : rate;
    wire [16:0] expected = 17'h1ffff << (exponent - 1);
    assign ok = mask == expected;
endmodule
EOF

cat > check-logic.ys <<'EOF'
read_verilog units.v
hierarchy -top arty_top_core_sync_engine_filter
proc
setattr -unset init arty_top_core_sync_engine_filter/macc
expose -input arty_top_core_sync_engine_filter/macc arty_top_core_sync_engine_filter/dsp_j
expose arty_top_core_sync_engine_filter/packed_disp arty_top_core_sync_engine_filter/eff_ok arty_top_core_sync_engine_filter/eff_stored
read_verilog filter_check.v
hierarchy -check -top filter_check
proc
flatten
opt -full
opt_clean -purge
check -assert
sat -verify -prove ok 1 -show-inputs
design -reset
read_verilog units.v
hierarchy -top arty_top_core_client
proc
setattr -unset init arty_top_core_client/kx?
expose -input arty_top_core_client/ix arty_top_core_client/kx0 arty_top_core_client/kx1 arty_top_core_client/kx2 arty_top_core_client/kx3
expose arty_top_core_client/pt_s
read_verilog poll_check.v
hierarchy -check -top poll_check
proc
flatten
opt -full
opt_clean -purge
check -assert
sat -verify -seq 2 -prove-skip 1 -prove ok 1 -show-inputs
EOF
yosys -s check-logic.ys
