// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) if (!rst_net) begin
    assert (st<=4);
    if (out_ready && !out_valid) begin
        assert (st==0);
        assert (!inp_valid || (inp_ready && inp_data[1] && !pad && !abort));
    end
    cover (out_ready && !out_valid && inp_valid);
    cover (out_ready && !out_valid && !inp_valid);
end
endmodule
