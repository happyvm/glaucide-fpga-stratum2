#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# Unbounded proof of two logical registered stages in a shared queue.
# Usage: bash tools/formal/arty_metadata_chain.sh <generated arty_top.v> [work]
set -euo pipefail
rtl=$(realpath "${1:?expected generated arty_top.v}")
work=$(realpath -m "${2:-out/formal/metadata_chain}")
mkdir -p "$work"
sed -n '/^module arty_top_txhdl_chan #(/,/^endmodule$/p; /^module arty_top_txhdl_chan_chain #(/,/^endmodule$/p' "$rtl" > "$work/channels.v"
cd "$work"
cat > compare.v <<'EOF'
module compare(input clk, rst, tx_valid, rx_ready, input [1:0] tx_data);
    // Datapath bits never interact. Two arbitrary independent bits suffice
    // to prove the data ordering for any width, including 168 and 266.
    wire [1:0] middle, expected, actual;
    wire middle_ready, middle_valid, expected_ready, expected_valid;
    wire actual_ready, actual_valid;
    arty_top_txhdl_chan #(.W(2)) first(clk, rst, tx_data, tx_valid,
        expected_ready, middle, middle_valid, middle_ready);
    arty_top_txhdl_chan #(.W(2)) second(clk, rst, middle, middle_valid,
        middle_ready, expected, expected_valid, rx_ready);
    arty_top_txhdl_chan_chain #(.W(2)) candidate(clk, rst, tx_data, tx_valid,
        actual_ready, actual, actual_valid, rx_ready);
    always @(posedge clk) begin
        assert (expected_ready == actual_ready);
        assert (expected_valid == actual_valid);
        assert (expected == actual);
    end
endmodule
EOF
cat > compare.sby <<'SBY'
[options]
mode prove
depth 32
aigsmt none
[engines]
abc pdr
[script]
read_verilog -formal channels.v compare.v
prep -top compare
[files]
channels.v
compare.v
SBY
sby -f compare.sby
