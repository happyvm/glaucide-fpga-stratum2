// SPDX-License-Identifier: Apache-2.0
// Count the complete intervals between observed phase changes. Keep
// partial intervals separate and saturate the count of quiet samples.
reg [2:0] idle_sys = 0;
reg initial_phase = 1;
reg [17:0] total = 0;
wire [17:0] partial = initial_phase ? {15'b0, idle_sys} : total + {15'b0, idle_sys} - 18'd3;
wire [17:0] at_tick = tick ? partial : total;
wire signed [17:0] difference = partial - lag_head;
always @(posedge clk) begin
    if (rst) begin
        initial_phase <= 1;
        idle_sys <= 0;
        total <= 0;
    end else if (tick) begin
        initial_phase <= 0;
        idle_sys <= 0;
        total <= partial;
    end else if (idle_sys < 7)
        idle_sys <= idle_sys + 1;
end
always @* begin
    assert(quiet == idle_sys);
    assert(lag == partial);
    assert(last_tick_lag == total);
    assert(anchor == at_tick);
    assert(drift == difference);
    assert(late == (difference > 18'sd8));
    cover(!rst && !initial_phase && tick && difference == 8 && !late);
    cover(!rst && !initial_phase && tick && difference == 9 && late);
    cover(!rst && !initial_phase && tick && difference == -1 && !late);
    cover(!rst && !initial_phase && tick && lag < lag_head && late);
    cover(!rst && !initial_phase && tick && lag > lag_head && !late && difference < 0);
    cover(!rst && !initial_phase && tick && idle_sys == 7 && total != partial);
end
endmodule
