// SPDX-License-Identifier: Apache-2.0
// Independent header image and occupancy, in 32-bit words.
reg [2:0] stage = 0;
reg [95:0] macs = 0;
reg [15:0] link = 0;
reg short_end = 0, drop = 0;
wire short_word = !pay_data[3];
wire accept = stage == 4 && pay_valid && out_ready;
wire emit = stage != 0 && out_ready && (stage != 4 || pay_valid);
always @(posedge clk_net) begin
    if (rst_net) stage <= 0;
    else begin
        if (pay_valid) begin
            assume (pay_data[5:2] == 8 || pay_data[5:2] == 12 ||
                    pay_data[5:2] == 14 || pay_data[5:2] == 15);
            assume (pay_data[1] || (pay_data[5:2] == 15 && !pay_data[0]));
        end
        assert (stage <= 5 && hdr_ready == (stage == 0 && hdr_valid));
        assert (pay_ready == accept && out_valid == emit);
        if (stage == 0) assert (st == 0);
        if (stage >= 1 && stage <= 3) begin
            assert (st == 1 && count + 1 == stage);
            assert (header[127:96] == macs[95:64]);
            if (stage <= 2) assert (header[95:64] == macs[63:32]);
            if (stage == 1) assert (header[63:32] == macs[31:0]);
        end
        if (stage == 4) assert (st == 2);
        if (stage == 5) assert (st == 3 && n == (short_end ? 1 : 2) && error == drop);
        if (stage != 0) assert (carry == link);
        if (hdr_ready) begin
            stage <= 1;
            macs <= {hdr_data[63:16],mac};
            link <= hdr_data[15:0];
        end
        if (emit && stage <= 3) begin
            assert (out_data == {macs[95:64],6'b111100});
            stage <= stage + 1;
            macs <= macs << 32;
        end
        if (accept) begin
            assert (out_data[37:6] == {link,pay_data[37:22]});
            assert (out_data[5:2] == (pay_data[5:2] == 8 ? 14 : 15));
            assert (out_data[1] == (short_word && pay_data[1]));
            assert (out_data[0] == (out_data[1] && pay_data[0]));
            link <= pay_data[21:6];
            if (pay_data[1]) begin
                stage <= short_word ? 0 : 5;
                short_end <= !pay_data[2];
                drop <= pay_data[0];
            end
        end
        if (emit && stage == 5) begin
            assert (out_data == {link,16'd0,short_end ? 4'h8 : 4'hc,1'b1,drop});
            stage <= 0;
        end
        cover (accept && pay_data[1] && short_word);
        cover (stage == 5 && emit && short_end && drop);
        cover (stage == 5 && !out_ready && !short_end);
    end
end
endmodule
