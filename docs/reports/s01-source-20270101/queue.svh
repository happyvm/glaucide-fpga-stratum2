// SPDX-License-Identifier: Apache-2.0
// Track frame boundaries independently at both pins. Bit 1 is last.
reg producing=0, consuming=0, prior_gap=0;
always @(posedge clk) begin
    if (rst) begin
        producing<=0;
        consuming<=0;
        prior_gap<=0;
    end else begin
        if (tx_ready && tx_valid) producing<=!tx_data[1];
        if (rx_valid && rx_ready) consuming<=!rx_data[1];
        prior_gap<=producing && tx_ready && !tx_valid;
        assert (!tail_v || head_v);
        assert (producing==(tail_v ? !tail[1] : head_v ? !head[1] : consuming));
        assert (!consuming || rx_valid || prior_gap);
        cover (consuming && !rx_valid);
    end
end
endmodule
