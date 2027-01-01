// SPDX-License-Identifier: Apache-2.0
// An empty FCS input with debt cannot be charged to the absence of an
// unrelated new header if the previous payload is still in the pipeline.
reg [2:0] missing_pay = 0;
reg [1:0] launch = 0, prefix_take = 0;
reg purging = 0;
wire gap_pay = arb_st && ep_tx_ready && !arb_pv;
always @(posedge clk_net) begin
    if (rst_net) begin
        missing_pay<=0;
        launch<=0;
        prefix_take<=0;
        purging<=0;
    end else begin
        missing_pay<={missing_pay[1:0],gap_pay};
        launch<={launch[0],header};
        prefix_take<={prefix_take[0],head_in};
        purging<=cap_drain;
        if (!debt && !cap_drain)
            assert (!arb_st && eh_tx_ready);
        if (!b_rx_valid && debt && !cap_drain && !purging)
            assert (missing_pay[2] || prefix_take[1] || |launch);
        cover (!b_rx_valid && debt && !cap_drain && !purging && missing_pay[2] && !prefix_take[1] && !launch);
        cover (!b_rx_valid && debt && !cap_drain && !purging && !missing_pay[2] && prefix_take[1] && !launch);
    end
end
endmodule
