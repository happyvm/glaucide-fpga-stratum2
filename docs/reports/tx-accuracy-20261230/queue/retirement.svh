// SPDX-License-Identifier: Apache-2.0
// Check the local SYS resolution contract from synchronized events onwards.
// The TX source waits for the previous acknowledgement before resolving again.
reg waiting = 0, ack_ref = 0, last_bad = 0, stalled = 0;
reg [63:0] sampled = 0;
reg [139:0] receipt = 0;
wire [63:0] at_sfd = time_rw[95:32] - 64'd86;
wire deliver = waiting && stamps_ready;
always @* begin
    assume(rst || !(ok_e && bad_e));
    assume(rst || !waiting || !(ok_e || bad_e));
    assert(cap == sampled);
    assert(pend == waiting);
    assert(ack == ack_ref);
    assert(retire == (ok_e || bad_e));
    assert(stamps_valid == deliver);
    if (waiting) assert(stamps_data == receipt);
    if (last_bad) assert(!pend && !stamps_valid);
    if (!rst && bad_e) assert(!send);
end
always @(posedge clk) begin
    if (rst) begin
        waiting <= 0;
        sampled <= 0;
        ack_ref <= 0;
        last_bad <= 0;
        stalled <= 0;
    end else begin
        if (sfd_e) sampled <= at_sfd;
        if (ok_e) receipt <= {cookie_head, sfd_e ? at_sfd : sampled};
        waiting <= ok_e || (waiting && !stamps_ready);
        ack_ref <= ack_ref ^ (bad_e || deliver);
        last_bad <= bad_e;
        stalled <= waiting && !stamps_ready;
    end
end
always @* if (!rst) begin
    cover(bad_e && sfd_e && stamps_ready && !stamps_valid);
    cover(last_bad && stamps_ready && !stamps_valid);
    cover(last_bad && ok_e && !stamps_valid);
    cover(stalled && stamps_valid && |stamps_data && sfd_e);
    cover(ok_e && sfd_e && sampled != at_sfd);
end
endmodule
