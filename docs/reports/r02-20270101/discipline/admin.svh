// SPDX-License-Identifier: Apache-2.0
// An epoch change restarts clock-based timers. The policy governing
// association withdrawal and common rate limits has independent state.
wire [39:0] policy={dd0,dd1,dd2,dd3,kx0,kx1,kx2,kx3,rate_set0,rate_set1,rate_set2,rate_set3,rate_prior};
reg [39:0] previous=0;
reg check_reset=0;
reg [1:0] current_slot;
reg [31:0] fresh_time;
always @(posedge clk_net) begin
    previous <= policy;
    current_slot <= ix;
    fresh_time <= time_rw[89:58];
    check_reset <= !rst_net && w_rebase;
    if (!rst_net) begin
        assert(!check_reset || policy==previous);
        assert(!check_reset || m_tm[current_slot][95:64]==fresh_time);
        assert(!w_rebase || !(send_s || send_q4 || send_q6 || w_kod || w_dis));
    end
end
endmodule
