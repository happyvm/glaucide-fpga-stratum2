// SPDX-License-Identifier: Apache-2.0
// Free pulse phases, at least three SYS samples per TX interval.
reg tx_beat = 0;
reg [2:0] observed = 0;
reg [6:0] misses = 0;
wire event_ref = observed[1] ^ observed[2];
always @* begin
    assume(!rst && !rst_tx);
    assert(tick == event_ref);
    assert(gap == (!event_ref && &misses));
    assert(!sfd_e || tick);
end
always @(posedge clk_tx) begin
    assume(tx_beat == observed[2]);
    tx_beat <= !tx_beat;
end

// The queue outputs and the delay comparator are all free, even after
// a decision. A pre-existing cancellation is sticky. The delay flag
// contributes only on the SYS edge seeing the first launch.
reg announced = 0, prior_cut = 0, decision = 0;
// Isolate a witness with no old reason for cancellation even between
// clock edges. This observation only selects a cover, never an assumption.
reg isolated = 1;
wire clean = !pending && !quarantine && !underrun && (!unres || reply);
always @($global_clock) if (!clean) isolated <= 0;
reg deadline_only = 0, non_reply = 0, timely = 0;
always @(posedge clk) begin
    observed <= {observed[1:0], tx_beat};
    misses <= event_ref ? 0 : {misses[5:0], 1'b1};
    assert(announced == launched);
    assert(expire == (announced ? decision : prior_cut));
    assert(!sfd_e || !announced);
    if (!announced && pending && reply) prior_cut <= 1;
    if (sfd_e) begin
        announced <= 1;
        decision <= prior_cut || (reply && (pending || late));
        deadline_only <= !prior_cut && !pending && reply && late;
        non_reply <= !prior_cut && !reply && late;
        timely <= !prior_cut && !pending && reply && !late;
    end
    if (ok_e || bad_e) begin
        announced <= 0;
        prior_cut <= 0;
        decision <= 0;
        deadline_only <= 0;
        non_reply <= 0;
        timely <= 0;
    end
    cover(gap && launched && !expire);
    cover(sfd_e && late && reply && !pending && !prior_cut && !expire);
end

// E is the internal launch. At E+3 the MAC presents the high nibble
// of the first data byte and the decision has crossed back into TX.
reg [1:0] age = 0;
reg cut_seen = 0, alive_at_launch = 0, locked = 0;
always @(posedge clk_tx) begin
    if (bad || ok) begin
        age <= 0;
        cut_seen <= 0;
    end else begin
        if (mute) cut_seen <= 1;
        if (take_sfd) begin
            age <= 1;
            alive_at_launch <= !mute;
        end else if (age && age < 3) age <= age + 1;
    end
    locked <= age == 3 && !ok && !bad;
    if (locked) assert(mute == cut_seen);
    if (age == 3) assert(mute == decision);
    if (cut_seen) assert(mute);
    if (ok) assert(!decision && age == 3 && !cut_seen);
    if (resolved && decision) assert(bad && !ok && mute);
    if (age == 3 && deadline_only) assert(mute && !ok);
    if (age == 3 && (timely || non_reply)) assert(!mute);
    cover(age == 3 && alive_at_launch && mute && deadline_only);
    cover(age == 3 && !mute && timely);
    cover(age == 3 && !mute && non_reply);
    cover(age == 3 && mute && prior_cut && !deadline_only);
    cover(resolved && deadline_only && isolated && clean && bad && !ok);
end

`ifdef DIRECTED
// Only for finding witnesses and checking counterexamples.
reg [8:0] step = 0;
always @($global_clock) begin
    assume(clk == step[0]);
    assume(clk_tx == (step[2] && (step < 164 || step >= 188)));
    step <= step + 1;
end
`endif
endmodule
