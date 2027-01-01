// SPDX-License-Identifier: Apache-2.0
wire [10:0] suffix_len = wptr - cptr;
wire [10:0] committed_len = cptr - rptr;
wire [10:0] returning = rptr - rb;
wire ending = frames_valid && frames_data[1] && !abort_in;
always @(posedge clk) begin
    // Format of the FCS stream (including the word still waiting at SYS).
    if (!rst && f_w && frames_valid && !abort_in) begin
        if (frames_data[1]) assume (suffix_len >= 15);
        else assume (suffix_len < 379);
    end
    assume (!underrun);
    assert (suffix_len <= 379);
    assert (used == suffix_len + committed_len + returning);
    assert (used <= 1024);
    assert (!full || committed_len + returning >= 645);
    if (prior_heads) begin
        assert (!busy || unres);
        assert (!busy || reserved);
        assert (!span || committed_len >= (span - 1) * 16 + 1);
        assert (busy || committed_len >= span * 16);
        assert (!cookie_full || committed_len >= 1008);
        if (!rst && f_w && ending && cookie_full) begin
            assert (reserved);
            assert (committed_len + returning <= 1009);
            assert (full || !busy);
            assert (full || committed_len == 1008);
            assert (!busy || committed_len == 1009);
            assert (!busy || hlast);
        end
    end
end
endmodule
