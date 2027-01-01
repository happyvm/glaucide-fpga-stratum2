// SPDX-License-Identifier: Apache-2.0
// Oracle for the two arithmetic stages. All operands and phase are free.
function [63:0] delta;
    input [63:0] x, y;
    begin delta = x + (~y) + 64'd1; end
endfunction
reg [63:0] a_ref = 0, b_ref = 0, d1_ref = 0, d2_ref = 0;
wire signed [64:0] total = $signed(a_ref) + $signed(b_ref);
wire [63:0] delay_ref = ($signed(d1_ref) < $signed(d2_ref))
    ? 64'd0 : delta(d1_ref, d2_ref);
wire [63:0] floor_ref = ($signed(precision) >= 0) ? (64'd1 << 32)
    : ($signed(precision) < -32) ? 64'd1 : (64'd1 << (32 + $signed(precision)));
reg captured = 0, converted = 0, wrapped = 0;
always @(posedge clk_net) begin
    assert(ra == a_ref);
    assert(rb == b_ref);
    assert(rd1 == d1_ref);
    assert(rd2 == d2_ref);
    assert(samples_data[361:298] == a_ref);
    assert(rho == floor_ref);
    assert(samples_data[297:234] == (b_ref > floor_ref ? b_ref : floor_ref));
    captured <= !rst_net && st == 2 && !wait_tx;
    converted <= !rst_net && st == 3 && captured;
    if (rst_net) begin
        a_ref <= 0;
        b_ref <= 0;
        d1_ref <= 0;
        d2_ref <= 0;
    end else if (st == 2 && !wait_tx) begin
        a_ref <= delta(measure_t2, measure_t1);
        b_ref <= delta(t3, measure_t4);
        d1_ref <= delta(measure_t4, measure_t1);
        d2_ref <= delta(t3, measure_t2);
        wrapped <= measure_t1[63:32] == 32'hffffffff && measure_t4[63:32] == 0;
    end else if (st == 3) begin
        a_ref <= total >>> 1;
        b_ref <= delay_ref;
    end
    cover(converted && st == 4 && !rst_net && wrapped && rb > rho);
    cover(captured && st == 3 && !rst_net && total[64] && total[0]);
    cover(captured && st == 3 && !rst_net && $signed(d1_ref) < $signed(d2_ref));
    cover(converted && st == 4 && !rst_net && rb == 0 && rho == 1);
    cover(converted && st == 4 && !rst_net && rb < rho && rho == 64'h100000000);
    cover(captured && st == 3 && !rst_net && a_ref == 64'h8000000000000000);
end
