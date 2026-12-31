#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Prove the six fields in each updated row match a register reference.
# This isolates the memory and its addressing from arithmetic properties.
# Usage: bash tools/formal/selection_metadata.sh target/release/formal_gen
set -euo pipefail
generator=${1:-target/release/formal_gen}
work=$(mktemp -d)
trap 'rm -f "$work"/selection-probe.{v,ys,vcd}; rmdir "$work"' EXIT
# formal_gen emits one module. Add the monitor inside it to observe both
# the stored values and the actual DIST and OUT read paths.
"$generator" selection | sed '/^endmodule$/d' > "$work/selection-probe.v"
cd "$work"
cat >> selection-probe.v <<'EOF'
    wire [3:0] row_ok;
    wire [287:0] read_fields = {ref_id, rdl_w, rds_w, dly_w, dsp_w, t4i};
    genvar row;
    generate for (row = 0; row < 4; row = row + 1) begin: reference
        reg seen = 0;
        reg [287:0] shadow;
        always @(posedge clk) begin
            if (rst) seen <= 0;
            else if (stats_valid && stats_ready && stats_data[452:437] >= epoch && stats_data[436:435] == row) begin
                shadow <= {stats_data[159:64], stats_data[369:242], stats_data[63:0]};
                seen <= 1;
            end
        end
        wire stored = {rid[row], rdl[row], rds[row], dly[row], dsp[row], t4[row]} == shadow;
        wire measuring = s_dist && ia == row;
        wire winner = s_out && selected_data[492] && selected_data[491:490] == row;
        assign row_ok[row] = !seen || (stored && (!measuring || read_fields == shadow)
                                              && (!winner || selected_data[287:0] == shadow));
    end endgenerate
    (* keep *) wire metadata_ok = &row_ok && (!s_dist || meta_peer == ia)
                                       && (!s_out || meta_peer == sp);
endmodule
EOF
cat > selection-probe.ys <<'EOF'
read_verilog -noautowire selection-probe.v
prep -top selection -flatten
memory_map
opt -full
opt_clean -purge
sat -verify -tempinduct -maxsteps 3 -prove metadata_ok 1 -timeout 80 -show st,ph,ia,rst,stats_valid,stats_ready,metadata_ok,row_ok -dump_vcd selection-probe.vcd
EOF
yosys -s selection-probe.ys
