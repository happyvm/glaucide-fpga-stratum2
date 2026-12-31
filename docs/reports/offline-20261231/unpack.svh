// SPDX-License-Identifier: Apache-2.0
// A reference queue stores complete output tuples, including terminal flags.
reg [39:0] fifo = 0;
reg [2:0] size = 0;
wire push = inp_ready && inp_valid;
wire pop = out_ready && out_valid;
wire [3:0] mask = inp_data[5:2];
wire [1:0] flags = inp_data[1:0];
always @(posedge clk_tx) begin
    if (rst_tx) begin
        fifo <= 0;
        size <= 0;
    end else begin
        if (push) begin
            assume (mask == 8 || mask == 12 || mask == 14 || mask == 15);
            assume (flags[1] || (mask == 15 && !flags[0]));
        end
        assert (size <= 4 && n == size);
        assert (pop == (out_ready && size != 0));
        assert (push == (inp_valid && (size == 0 || (size == 1 && out_ready))));
        if (pop) begin
            assert (out_data == fifo[39:30]);
            fifo <= {fifo[29:0],10'b0};
            size <= size - 1;
        end
        if (push) begin
            size <= mask == 8 ? 1 : mask == 12 ? 2 : mask == 14 ? 3 : 4;
            fifo <= {inp_data[37:30], mask == 8 ? flags : 2'b0,
                     inp_data[29:22], mask == 12 ? flags : 2'b0,
                     inp_data[21:14], mask == 14 ? flags : 2'b0,
                     inp_data[13:6], flags};
        end
        cover (size == 4 && !out_ready);
        cover (push && pop && flags == 3);
        cover (pop && out_data[1] && !out_data[0]);
    end
end
endmodule
