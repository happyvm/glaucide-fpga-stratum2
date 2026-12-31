// SPDX-License-Identifier: Apache-2.0
// Observe the tagged store between resets. sfd and underrun are external
// observations. A failed transfer must retire without publishing a stamp.
always @* assume(!rst && !rst_tx);

reg started = 0, sampled = 0, closed = 0, successful = 0;
reg outstanding = 0, marked = 0;
always @(posedge clk_tx) begin
    if (start) begin
        assert(!outstanding && started == closed);
        outstanding <= 1;
        marked <= 0;
        started <= !started;
    end
    if (take_sfd) begin
        assert(outstanding && !marked && sfd);
        sampled <= !sampled;
        marked <= 1;
    end
    if (ok || bad) begin
        assert(outstanding && started != closed);
        assert(!(ok && bad));
        if (ok) begin
            assert(marked && !underrun);
            successful <= !successful;
        end
        outstanding <= 0;
        closed <= !closed;
    end
end
always @* begin
    assert(outstanding == unres);
    assert(sampled == t_sfd && successful == t_ok);
    assert((successful ^ closed) == t_bad);
end

reg consumed_sfd = 0, consumed_success = 0, retired = 0;
reg available = 0, queued = 0, saw_error = 0, stalled = 0;
reg [63:0] capture = 0;
reg [139:0] expected = 0;
wire [63:0] corrected = time_rw[95:32] - 64'd258;
always @(posedge clk) begin
    assert(queued == pend);
    assert(send == (queued && stamps_ready));
    assert(stamps_valid == send);
    assert(!(ok_e && bad_e));
    if (sfd_e) begin
        assert(!queued && !available && sampled != consumed_sfd);
        consumed_sfd <= !consumed_sfd;
        capture <= corrected;
        available <= 1;
    end
    if (ok_e || bad_e) begin
        assert(!queued && retired != closed);
        assert(sampled == (consumed_sfd ^ sfd_e));
        retired <= !retired;
        available <= 0;
        if (ok_e) begin
            assert(successful != consumed_success && (available || sfd_e));
            consumed_success <= !consumed_success;
            expected <= {cookie_head, (sfd_e ? corrected : capture)};
            queued <= 1;
        end else begin
            assert(successful == consumed_success);
            saw_error <= 1;
        end
    end
    if (queued) begin
        assert(stamps_data == expected);
        if (!stamps_ready) stalled <= 1;
    end
    if (send) begin
        assert(queued && !available);
        queued <= 0;
    end
    cover(send && saw_error && stalled && |stamps_data[127:64]);
end
endmodule
