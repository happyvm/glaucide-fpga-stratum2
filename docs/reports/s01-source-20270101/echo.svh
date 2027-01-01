// SPDX-License-Identifier: Apache-2.0
reg mid=0;
always @(posedge clk_net) begin
    if (rst_net) mid<=0;
    else begin
        if (payload_valid && payload_ready) mid<=!payload_data[1];
        assert (!@MODE || mid);
        cover (@MODE && !payload_valid);
    end
end
endmodule
