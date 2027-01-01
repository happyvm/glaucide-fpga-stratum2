// SPDX-License-Identifier: Apache-2.0
// Count only edges in the domain which has the next move.
// The read side may stall for lack of room in fast_words at rank 3.
wire [4:0] held1 = writes - r1;
wire [2:0] remaining = !full ? 0 : held1 != 16 ? 1 :
    used != 16 ? 2 : available != 0 ? 3 : w1 != reads ? 4 : 5;
wire productive = remaining > 2 ? f_r && (remaining > 3 || out_ready) : f_w;
reg follow = 0;
reg [2:0] expected = 0;
always @(posedge clk) begin
    follow <= !rst && full;
    expected <= remaining - productive;
    if (follow) assert (remaining == expected);
    if (remaining == 3) assert (!empty);
    if (remaining == 0) assert (!full);
    cover (remaining == 5);
    cover (remaining == 4);
    cover (remaining == 3 && !out_ready && f_r);
    cover (remaining == 2);
    cover (remaining == 1);
    cover (follow && !full);
end
endmodule
