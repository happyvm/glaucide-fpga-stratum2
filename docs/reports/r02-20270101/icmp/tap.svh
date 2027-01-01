// SPDX-License-Identifier: Apache-2.0
// Passive copies, including the exact lane mask. This monitor imposes
// no assumptions on producer pacing or on the echo output's backpressure.
wire [31:0] folded = {16'd0,sum_w[31:16]} + {16'd0,sum_w[15:0]};
wire outer_ok = (folded==32'hffff || folded==32'h1fffe) && !payload_data[0];
always @(posedge clk_net) if (!rst_net) begin
    assert (error_beat[2] == (payload_valid && payload_ready));
    if (error_beat[2]) begin
        assert (error_beat[38:3]==payload_data[37:2]);
        assert (error_beat[1]==payload_data[1]);
        assert (error_beat[0]==(payload_data[1] && outer_ok));
    end
    if (error_beat[2] && first) assert (meta_valid && meta_ready && error_dst==@DST@);
    if (!error_beat[2]) assert (!error_beat);
end
endmodule
