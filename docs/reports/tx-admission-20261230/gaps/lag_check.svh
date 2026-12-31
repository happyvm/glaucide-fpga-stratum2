// SPDX-License-Identifier: Apache-2.0
// Track remaining headroom, inversely to the three-bit delay register.
reg [3:0] room = 7;
reg [9:0] left = 1023;
reg [8:0] elapsed = 400;
reg renew = 0;
wire due = !tick && (room == 0);
wire [4:0] filled = room + 5'd3 + (left == 0);
always @(posedge clk) begin
    renew <= due;
    if (tick) begin
        left <= left - 1;
        room <= (renew || filled >= 7) ? 7 : filled[3:0];
    end else if (room != 0) room <= room - 1;
    if (due) elapsed <= 0;
    else if (elapsed < 400) elapsed <= elapsed + 1;
end
always @* begin
    assume(!rst);
    assert(left + age_quanta == 1023);
    assert(renew == restart_lag);
    assert(room <= 7 && room + quiet == 7);
    assert(due == gap);
    assert(elapsed <= 400 && recovery == 9'd400 - elapsed);
    assert(quarantine == (due || elapsed < 400));
    cover(gap && !recovery);
    cover(gap && recovery);
    cover(quarantine && tick && renew);
end
endmodule
