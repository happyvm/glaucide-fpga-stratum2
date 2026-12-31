// SPDX-License-Identifier: Apache-2.0
reg [8:0] words = 0;
reg skipping = 0;
wire excess = words == 378 && inp_data[3];
wire consume = inp_valid && (out_ready || skipping);
always @(posedge clk_net) begin
    if (rst_net) begin
        words <= 0;
        skipping <= 0;
    end else begin
        if (inp_valid) begin
            assume (inp_data[5:2] == 8 || inp_data[5:2] == 12 ||
                    inp_data[5:2] == 14 || inp_data[5:2] == 15);
            assume (inp_data[1] || (inp_data[5:2] == 15 && !inp_data[0]));
        end
        assert (words <= 378 && count == {words,2'b00});
        assert (skipping == drain && (!skipping || !words));
        assert (inp_ready == consume && out_valid == (consume && !skipping));
        if (out_valid) begin
            if (excess) assert (out_data[5:0] == 6'b111011);
            else assert (out_data == inp_data);
        end
        if (consume) begin
            if (inp_data[1] || excess) begin
                skipping <= !inp_data[1];
                words <= 0;
            end else if (!skipping) words <= words + 1;
        end
    end
end
`ifdef WITNESSES
reg [9:0] i = 0;
always @(posedge clk_net) begin
    i <= i+1;
    assume (!rst_net && inp_valid && out_ready == (i <= 378));
    assume (inp_data[5:0] == {4'hf,i == 380,1'b0});
    cover (out_valid && out_data[0]);
    cover (drain && !out_ready && inp_ready && inp_data[1]);
end
`endif
endmodule
