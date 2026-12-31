// SPDX-License-Identifier: Apache-2.0
// Observe every pattern of synchronized TX edge detections in SYS.
// ref_delta counts productive SYS periods minus four per TX edge.
// Silence saturates after seven empty samples. The eighth enters hold.
reg [17:0] ref_delta = 0;
reg [3:0] silence = 0;
reg [8:0] age = 400;
reg seen_edge = 0;
wire long_stop = !tick && silence >= 7;
wire [17:0] from_anchor = lag - last_tick_lag;
always @(posedge clk) begin
    assert (watch);
    assert (silence <= 8 && age <= 400);
    assert (quiet == (silence >= 7 ? 7 : silence));
    assert (lag == ref_delta);
    if (seen_edge) assert (from_anchor == {15'b0,quiet} - 18'd3);
    assert (anchor == (tick ? ref_delta : last_tick_lag));
    assert (gap == long_stop);
    assert (recovery + age == 400);
    assert (quarantine == (long_stop || age < 400));
    if (rst) begin
        seen_edge <= 0;
        ref_delta <= 0;
        silence <= 0;
        age <= 400;
    end else begin
        if (tick) seen_edge <= 1;
        if (!long_stop) ref_delta <= ref_delta + 1 - (tick ? 4 : 0);
        if (tick) silence <= 0;
        else if (silence < 8) silence <= silence + 1;
        if (long_stop) age <= 0;
        else if (age < 400) age <= age + 1;
        cover (seen_edge && long_stop && !recovery);
        cover (seen_edge && tick && age == 0);
        cover (tick && ref_delta[17] && !quarantine);
    end
end
endmodule
