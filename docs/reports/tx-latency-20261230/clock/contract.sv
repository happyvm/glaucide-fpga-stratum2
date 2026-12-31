// SPDX-License-Identifier: Apache-2.0
// One step per network cycle. Edge is a nondeterministic TX clock enable.
// No more than one observable toggle per interval, including during stalls.
module contract(input clk, reset, tx_edge, v6, auth, input [15:0] size);
    wire [15:0] remaining, wait_cycles;
    wire phase, stage1, stage2, prior, tick;
    wire [63:0] delay;
    arty_top_core_lat dut(
        .clk_net(clk), .rst_net(reset), .rst_tx(reset), .rst(reset),
        .clk_tx(clk), .tx_edge(tx_edge),
        .route(v6 ? 64'h2021 : 64'h1e73), .signed_rw(auth), .body_rw(size),
        .latency(delay), .probe({phase,stage1,stage2,prior,tick,remaining,wait_cycles}));

    reg [2:0] history = 0;
    reg parity = 0;
    reg [15:0] budget = 0;
    wire [19:0] sum = budget + (size == 0 ? 20'd0 : 20'd96 + size * 20'd4);
    wire [15:0] due = sum >= 65535 ? 16'hffff : sum[15:0];
    wire [15:0] idle = auth ? (v6 ? 175 : 170) : (v6 ? 45 : 40);
    wire [15:0] expected = due <= idle ? 0 : due - idle;

    always @(posedge clk) begin
        if (reset) begin
            history <= 0;
            parity <= 0;
            budget <= 0;
        end else begin
            assume(size == 0 || (60 <= size && size <= 1514));
            assert(phase == parity);
            assert((phase ^ stage1) == history[0]);
            assert((stage1 ^ stage2) == history[1]);
            assert((stage2 ^ prior) == history[2]);
            assert(tick == history[2]);
            assert(remaining == budget);
            assert(wait_cycles == expected);
            history <= {history[1:0],tx_edge};
            parity <= parity ^ tx_edge;
            budget <= history[2] ? (due > 2 ? due - 2 : 0) : due;
            cover(tick && size == 1514 && wait_cycles != 0 && auth && v6);
            cover(!tick && size == 60 && wait_cycles != 0 && !auth && !v6);
            cover(due == 65535 && size != 0);
            cover(remaining != 0 && size == 0 && !tick && !tx_edge);
            cover(remaining != 0 && size == 0 && tick);
        end
    end
endmodule
