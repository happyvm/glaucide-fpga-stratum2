// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) if (!rst_net) begin
    assert (tx_guard==stratum[5]);
    if (stratum[5]) begin
        assert (!go && !reply_meta_valid);
        assert (!reply_valid || !reply_data[1] || reply_data[0]);
    end
end
endmodule
