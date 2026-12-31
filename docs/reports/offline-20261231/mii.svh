// SPDX-License-Identifier: Apache-2.0
// Upper bound on *additional* active TX edges before a continuously
// presented byte is accepted. Even a one-byte frame may leave all 16
// preamble cycles plus two data cycles and 23 idle decrements ahead.
wire [5:0] after_byte = last ? 24 : (short ? 0 : 1);
wire [5:0] distance = is_idle ? cnt :
    is_pre ? 18 - cnt + after_byte :
    is_lo ? 1 + after_byte : is_hi ? after_byte : 0;
reg blocked = 0;
reg [5:0] previous = 0;
always @(posedge clk_tx) begin
    blocked <= !rst_tx && frames_valid && !frames_ready;
    previous <= distance;
    if (!rst_tx) begin
        assert (distance <= 41);
        assert (!frames_valid || frames_ready || distance != 0);
        if (blocked) assert (distance < previous);
        if (is_hi && short && !last && frames_valid) assert (frames_ready);
        if (is_hi && last) assert (ended);
        cover (frames_valid && distance == 41);
        cover (blocked && frames_ready && muted);
        cover (is_hi && !last && frames_ready && frames_data[1]);
    end
end
endmodule
