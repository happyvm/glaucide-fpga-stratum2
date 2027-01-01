// SPDX-License-Identifier: Apache-2.0
// An empty output slot forces the preceding queue to have had room.
// Account for legitimate non-emitting transitions separately.
wire request_h = (h0_rx_valid && !reserve) || h1_rx_valid || h2_rx_valid || h3_rx_valid;
wire no_head = !arb_st && eh_tx_ready && !request_h;
wire no_word = arb_st && ep_tx_ready && !arb_pv;
reg [2:0] missing = 7;
reg [1:0] accepted = 0;
reg discard_prev = 0;
always @(posedge clk_net) begin
    if (rst_net) begin
        missing<=7;
        accepted<=0;
        discard_prev<=0;
    end else begin
        missing<={missing[1:0],no_head || no_word};
        accepted<={accepted[0],head_in};
        discard_prev<=cap_drain;
        if (!b_rx_valid)
            assert (missing[2] || accepted[1] || discard_prev);
        cover (!b_rx_valid && !missing[2] && accepted[1] && !discard_prev);
        cover (no_word && !b_rx_valid);
    end
end
endmodule
