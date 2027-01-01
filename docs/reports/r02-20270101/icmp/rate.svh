// SPDX-License-Identifier: Apache-2.0
// Payload acceptance is possible exactly when all non-rate requirements
// are met and no unexpired quiet interval remains.
wire eligible = data_valid && st == 1 && !open_w && tx_st == 0
    && len >= 8 && len <= 1518 && data_data[37:22] != 0
    && data_data[5:2] == 15 && !data_data[1] && !data_data[0];
always @(posedge clk_net) if (!rst_net) begin
    assert (capture == (eligible && silence == 0));
    assert (cooldown <= 5000000);
    if (silence == 1) assert (!capture && tx_st == 0);
end
endmodule
