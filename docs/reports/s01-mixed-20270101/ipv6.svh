// SPDX-License-Identifier: Apache-2.0
// Check only forwarded echo data. Generated NDP messages have another owner.
always @(posedge clk_net) begin
    if (echo) begin
        assert (payload_ready == (payload_valid && out_ready));
        assert (out_valid == payload_ready);
        assert (!req_valid);
        if (payload_ready) assert (out_data[5:1]==payload_data[5:1]);
    end
    if (echo_first && take) assert (payload_ready && out_valid && req_valid && !payload_data[1]);
    cover (echo && payload_valid && payload_data[1] && !out_ready);
    cover (echo && payload_ready && payload_data[1]);
end
endmodule
