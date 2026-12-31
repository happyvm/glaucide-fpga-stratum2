// SPDX-License-Identifier: Apache-2.0
// Un front TX ne peut pas rattraper les trois échantillons système du précédent.
reg beat = 0;
reg [2:0] observed = 0;
reg [6:0] misses = 0;
wire event_ref = observed[1] ^ observed[2];
always @* begin
    assume(!rst && !rst_tx);
    // Invariant de la file démontré dans queue.svh.
    assume(!expire || (pending && reply));
    assert(tick == event_ref);
    assert(gap == (!event_ref && &misses));
    assert(!sfd_e || tick);
end
always @(posedge clk_tx) begin
    assume(beat == observed[2]);
    beat <= !beat;
end
reg decision = 0;
always @(posedge clk) begin
    observed <= {observed[1:0], beat};
    misses <= event_ref ? 0 : {misses[5:0], 1'b1};
    if (sfd_e) decision <= pending && reply;
    if (ok_e || bad_e) decision <= 0;
end

// Front E du SFD, puis E+1 (PRE, 16), E+2 (LO, 1), E+3 (HI, 1).
reg [1:0] age = 0;
reg cut_seen = 0, alive_at_launch = 0;
reg locked = 0;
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
    cover(age == 3 && alive_at_launch && mute);
    cover(age == 3 && !mute);
end
always @(posedge clk) cover(gap && launched && !expire);
`ifdef DIRECTED
reg [8:0] step = 0;
always @($global_clock) begin
    assume(clk == step[0]);
    assume(clk_tx == (step[3] && (step > 20) && (step < 72 || step > 90)));
    step <= step + 1;
end
`endif
endmodule
