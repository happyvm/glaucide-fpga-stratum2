// SPDX-License-Identifier: Apache-2.0
// Unrestricted sampled heartbeat, including consecutive and repeated gaps.
reg [6:0] history = 0;
reg [8:0] elapsed_misses = 400;
wire due = !tick && &history;
always @(posedge clk) begin
    if (rst) begin
        history <= 0;
        elapsed_misses <= 400;
    end else begin
        history <= tick ? 0 : {history[5:0],1'b1};
        if (due) elapsed_misses <= 0;
        else if (elapsed_misses < 400) elapsed_misses <= elapsed_misses + 1;
    end
end
always @* begin
    assert(gap == due);
    assert(elapsed_misses <= 400 && recovery == 9'd400 - elapsed_misses);
    assert(quarantine == (due || elapsed_misses < 400));
    if (elapsed_misses == 399 && !due) assert(quarantine);
    if (elapsed_misses == 400 && !due) assert(!quarantine);
end
`ifdef WRAP
reg [9:0] step = 0;
always @(posedge clk) step <= step + 1;
always @* begin
    assume(!rst && tick == (step >= 8));
    cover(step == 407 && recovery == 1 && quarantine);
    cover(step == 408 && !recovery && !quarantine);
end
`else
always @* if (!rst) begin
    cover(gap && !recovery);
    cover(gap && recovery);
    cover(quarantine && tick);
end
`endif
endmodule
