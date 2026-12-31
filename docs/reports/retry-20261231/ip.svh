// SPDX-License-Identifier: Apache-2.0
// Account for every accepted header word and every input payload word.
// A truncated packet must still consume its remaining inputs.
localparam H = HEADER_WORDS;
reg active = 0, draining = 0, stalled = 0;
reg [3:0] header = 0;
wire push = active && header != 0 && out_ready;
wire forward = active && header == 0 && !draining && payload_valid && out_ready;
wire consume = forward || (draining && payload_valid);
wire complete = consume && payload_data[1];
always @(posedge clk_net) begin
    if (rst_net) begin
        active <= 0;
        header <= 0;
        draining <= 0;
        stalled <= 0;
    end else begin
        assert (active == !is_idle);
        assert (header <= H && (header != 0) == is_hdr);
        assert (draining == is_drain);
        assert (req_ready == (!active && req_valid && hdr_ready));
        assert (hdr_valid == req_ready);
        assert (out_valid == (push || forward));
        assert (payload_ready == consume);
        if (push) assert (!out_data[1] || header == 1);
        if (forward) begin
            assert (out_data[37:6] == payload_data[37:6]);
            if (payload_data[1]) assert (out_data[1]);
        end
        if (req_ready) begin
            active <= 1;
            header <= H;
            stalled <= 0;
        end
        if (active && !push && !consume) stalled <= 1;
        if (push) header <= header - 1;
        if (out_valid && out_data[1] && !complete) draining <= 1;
        if (complete) begin
            active <= 0;
            draining <= 0;
        end
        cover (complete && forward && !out_data[0] && stalled);
        cover (draining && complete && !out_ready);
        cover (push && header == 1 && out_data[1]);
        cover (forward && !complete && out_data[1]);
    end
end
endmodule
