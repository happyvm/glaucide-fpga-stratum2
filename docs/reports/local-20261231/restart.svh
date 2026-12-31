// SPDX-License-Identifier: Apache-2.0
// Bind the generated TX store to the board reset. Clock levels are free
// for the proof, including arbitrary pauses and loss of MMCM lock.
wire hold;
arty_reset barrier(.clk_sys(clk), .clk_net(clk), .clk_sync(clk),
    .clk_rx(rx), .clk_tx(clk_tx), .locked(locked),
    .rst_sys(rst), .rst_tx(rst_tx), .observe_hold(hold));
wire [4:0] flight = {hreq ^ hq1, hq1 ^ hq2, hq2 ^ hq3, hq3 ^ ha1, ha1 ^ ha2};
reg issued = 0, received = 0;
reg [10:0] launch = 0, delivered = 0;
always @(posedge clk) begin
    if (rst) begin
        issued <= 0;
        launch <= 0;
    end else if (offer) begin
        if (!hold) assert (flight == 0 && issued == received);
        launch <= cptr;
        issued <= !issued;
    end
end
always @(posedge clk_tx) begin
    if (rst_tx) begin
        delivered <= 0;
        received <= 0;
    end else if (hq_e) begin
        if (!hold && !rst) assert (issued != received && cx == launch);
        delivered <= launch;
        received <= !received;
    end
end
reg past = 0;
always @($global_clock) begin
    past <= 1;
    assert (hreq == issued && hq3 == received);
    assert (cx == launch && cpt == delivered);
    if (!hold && !rst) begin
        assert ($onehot0(flight));
        if (issued == received) assert (cx == cpt);
        if (past && $past(rst)) begin
            assert (!issued && !received && !flight);
            assert (cx == 0 && cpt == 0);
        end
    end
end
`ifdef REACH
reg [9:0] f_tick = 0;
reg f_lost = 0;
always @($global_clock) begin
    f_tick <= f_tick + 1;
    assume(locked == (f_tick != 376));
    assume(clk == f_tick[0]);
    assume(rx == f_tick[1]);
    assume(clk_tx == (f_tick[1] && (f_tick < 368 || f_tick >= 724)));
    assume(cptr == (f_tick < 340 ? 0 : f_tick < 368 ? 11'h123 : f_tick < 720 ? 11'h321 : 11'h456));
    if (rst && flight != 0 && cx == 11'h321) f_lost <= 1;
    if (f_tick == 366) cover(!rst && !flight && cpt == 11'h123);
    if (f_tick == 710) cover(cpt == 11'h123 && f_lost && hold && rst);
    if (f_tick == 778) cover(f_lost && !hold && !rst && !flight && cpt == 11'h456);
end
`endif
endmodule
