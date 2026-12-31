// SPDX-License-Identifier: Apache-2.0
// One arbitrary slot covers all 64 addresses over all pointer revolutions.
(* anyconst *) reg [5:0] slot;
reg [75:0] cookie_ref = 0;
reg [17:0] baseline_ref = 0;
reg [64:0] target_ref = 0;
reg reply_ref = 0, expired_ref = 0;
reg [6:0] pushed = 0, popped = 0, count = 0, boundary = 0;
reg [17:0] first_lag = 0;
reg assembling = 0;
reg readable = 0, sampled = 0;
reg [158:0] sample_ref = 0;
reg after_launch = 0, rejected = 0, rewound = 0, just_reset = 0;
wire [5:0] distance = slot - popped[5:0];
wire [6:0] before_boundary = boundary - popped;
wire pop = ok_e || bad_e;
wire abort_ref = frames_valid && frames_data[1:0] == 3;
wire write_ref = frames_valid && !full && !abort_ref && (!frames_data[1] || count < 64);
wire push = write_ref && frames_data[1];
wire [17:0] write_lag = assembling ? first_lag : anchor;
wire selected = popped[5:0] == slot;
wire update = push && pushed[5:0] == slot;
wire mark = ntp && !ntp_request && frames_data[5:2] == 12 && frames_data[6];
wire miss = before_boundary != 0 || (sfd_e && (target_head[64] ? outside : late));
wire forbid = miss && reply && !after_launch;

always @* begin
    assume(rst || !(ok_e && bad_e));
    assume(rst || !pop || count != 0);
    assume(rst || !sfd_e || (count != 0 && !after_launch));

    assert(cookie_wr == pushed && cookie_rd == popped);
    assert(watch);
    if (just_reset) assert(cookie_head == 0 && lag_head == 0 && !target_head && !count);
    assert(count <= 64 && count == pushed - popped);
    assert(cookie_full == (count == 64));
    assert(wr == write_ref && rewind == abort_ref);
    assert(commit == push);
    assert(assembling == (word_pos != 0) && word_pos <= 29);
    if (assembling) assert(start_lag == first_lag);
    if (pop && push && !rst) assert(popped[5:0] != pushed[5:0]);
    assert(stale == before_boundary && before_boundary <= count);
    assert(pending == (before_boundary != 0));
    if (distance < count) assert(expired_ref == (distance < before_boundary));
    assert(launched == after_launch && expire == rejected);
    assert(!expire || (reply && (before_boundary != 0 || after_launch)));
    assert(!after_launch || count != 0);
    assert(reply_ref == replies[slot]);
    if (selected && count != 0) assert(reply == reply_ref);
    assert(reject_w == forbid);

    // The memories survive reset. Their pointers and read registers reset.
    assert(cookies[slot] == cookie_ref);
    assert(baseline[slot] == baseline_ref);
    assert(targets[slot] == target_ref);
    if (update) assert(classic == mark);
    if (target_ref[64]) assert(reply_ref);
    // An empty-queue insertion can read and write the very same address.
    // The registered values must still come from the same old slot.
    if (sampled) assert({cookie_head,lag_head,target_head} == sample_ref);
    assert(!readable || count != 0);
    if (readable && selected)
        assert({cookie_head,lag_head,target_head} == {cookie_ref,baseline_ref,target_ref});
end

always @(posedge clk) begin
    just_reset <= rst;
    if (rst) begin
        pushed <= 0;
        popped <= 0;
        count <= 0;
        boundary <= 0;
        expired_ref <= 0;
        assembling <= 0;
        first_lag <= 0;
        sampled <= 0;
        readable <= 0;
        after_launch <= 0;
        rejected <= 0;
        rewound <= 0;
    end else begin
        if (write_ref && !assembling) first_lag <= anchor;
        if (write_ref || abort_ref) assembling <= !frames_data[1];
        rewound <= abort_ref;
        if (push) pushed <= pushed + 1;
        if (update) begin
            cookie_ref <= cookie_data;
            baseline_ref <= write_lag;
            target_ref <= {mark,lower};
            reply_ref <= ntp && !ntp_request;
        end
        if (pop) popped <= popped + 1;
        count <= count + push - pop;
        if (quarantine) begin
            boundary <= pushed + push;
            expired_ref <= 1;
        end else begin
            if (update) expired_ref <= 0;
            if (pop && popped == boundary) boundary <= popped + 1;
        end
        sampled <= selected;
        sample_ref <= {cookie_ref,baseline_ref,target_ref};
        readable <= !pop && count != 0;
        after_launch <= !pop && (after_launch || sfd_e);
        rejected <= !pop && (rejected || forbid);
    end
end

`ifdef WRAP
// Fill, pop while full, reuse slot 0, drain up to that slot, refresh.
reg [7:0] step = 0;
always @(posedge clk) step <= step + 1;
always @* begin
    assume(!rst && slot == 0 && !full && frames_data == 38'h72);
    assume(frames_valid == (step < 66));
    assume(quarantine == (step == 63));
    assume(!ok_e && (bad_e == (step >= 64 && step < 128)));
    assume(!sfd_e && ntp && !ntp_request);
    assume(cookie_data == step && anchor == 18'h20000 + step);
    assume(lower == 64'h8000000000000000 + step);
    cover(cookie_full && stale == 64 && !commit && pop);
    cover(cookie_wr == 65 && cookie_rd == 2 && stale == 62 && baseline_ref == 18'h20041);
    cover(readable && selected && sampled && cookie_rd == 64 && stale == 0 && sample_ref == {76'd65,18'h20041,1'b1,64'h8000000000000041});
end
`else
always @* if (!rst) begin
    cover(readable && selected && bad_e && push && |cookie_head && |lag_head);
    cover(readable && selected && ok_e && push && |cookie_head && |lag_head);
    cover(readable && quarantine && push && pop && stale != 0);
    cover(readable && !quarantine && stale == 1 && count > 1 && bad_e);
    cover(rewound && !assembling && update && write_lag != first_lag);
    cover(assembling && update && write_lag != anchor);
    cover(readable && selected && expire && !cookie_head && bad_e);
    cover(readable && !expire && pending && !reply && ok_e);
    cover(readable && selected && sfd_e && !pending && target_head[64] && outside && !late && reject_w && !pop);
    cover(readable && selected && !pending && rejected && after_launch && bad_e);
    cover(readable && selected && late && reply && !pending && !sfd_e && !after_launch && !reject_w);
    cover(quarantine && after_launch && !expire && pending && reply && !reject_w);
    cover(readable && selected && sfd_e && !pending && target_head[64] && !outside && late && !reject_w);
    cover(readable && selected && sfd_e && !pending && reply && !target_head[64] && !outside && late && reject_w);
    cover(readable && selected && sfd_e && !pending && reply && !target_head[64] && outside && !late && !reject_w);
    cover(readable && selected && target_head[64] && rejected && after_launch && bad_e && !ok_e && push);
    // The local environment intentionally permits an unrealistically early
    // SFD. This witness describes the precondition of a usable head.
    cover(sfd_e && selected && !readable && target_head != target_ref && !pop);
end
`endif
endmodule
