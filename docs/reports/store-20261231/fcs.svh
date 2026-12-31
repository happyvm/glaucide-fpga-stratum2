// SPDX-License-Identifier: Apache-2.0
// 1514 body octets at most for accepted non-aborts at the previous stage.
reg [8:0] emitted = 0, inputs = 0;
wire [15:0] already = {5'd0,emitted,2'b00};
wire [2:0] size = inp_data[5:2] == 8 ? 1 : inp_data[5:2] == 12 ? 2 :
                  inp_data[5:2] == 14 ? 3 : 4;
wire [4:0] cost = st == 0 ? 0 : st == 1 ? 16-emitted : st == 2 ? 2 : 1;
reg follow = 0;
reg [4:0] predicted;
always @(posedge clk_net) begin
    follow <= !rst_net && st != 0;
    predicted <= cost - out_ready;
    if (rst_net || (inp_ready && inp_data[1])) inputs <= 0;
    else if (inp_ready) inputs <= inputs + 1;
    if (rst_net) emitted <= 0;
    else begin
        if (inp_ready && !inp_data[0]) assume ({5'd0,inputs,2'b00} + size <= 1514);
        assert (inputs == (st == 0 ? emitted : 0));
        assert (st <= 4 && emitted <= 379 && (st == 0 || !error));
        if (st == 0) assert (count == already && emitted <= 378);
        if (st == 1) assert (count == already && emitted >= 1 && emitted < 15);
        if (st == 3) assert (count == 60 && emitted == 15);
        if (st == 2 || st == 4) begin
            assert (n >= 1 && n <= 4 && count >= 60 && count <= 1514);
            assert (count + (st == 4 ? 4 : 0) == already + n);
        end
        if (follow) assert (predicted == cost);
        assert (cost <= 15 && (st == 0) == (cost == 0));
        assert (inp_ready == (st == 0 && inp_valid && out_ready));
        if (st != 0) assert (out_valid == out_ready);
        if (inp_ready) begin
            assert (finished == inp_data[0]);
            assert (out_valid == (!inp_data[1] || inp_data[0] || already + size < 60));
        end
        assert (finished == (out_valid && out_data[1]));
        if (out_valid) begin
            if (out_data[1]) begin
                assert (out_data[0] == (st == 0));
                if (!out_data[0]) begin
                    assert (emitted >= 15);
                    assert (body_len == count);
                    assert (already + (out_data[5:2] == 8 ? 1 : out_data[5:2] == 12 ? 2 :
                            out_data[5:2] == 14 ? 3 : 4) == body_len + 4);
                end
                emitted <= 0;
            end else begin
                assert (out_data[5:0] == 6'b111100);
                emitted <= emitted+1;
            end
        end
        cover (cost == 15);
        cover (cost == 2 && !out_ready && st == 2);
        cover (finished && out_data[0]);
    end
end
endmodule
