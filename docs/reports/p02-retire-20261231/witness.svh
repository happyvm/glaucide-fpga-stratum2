// SPDX-License-Identifier: Apache-2.0
// Directed stimuli only for cover and negative controls. First commit at
// step 1, two words consumed at 6 and 7. A second frame is already queued.
reg [6:0] step = 0;
(* anyconst *) reg [1:0] scenario;
wire pause_sys = scenario == 0 && step >= 8 && step < 24;
wire discard = scenario == 1;
wire interrupt = scenario == 2 && step == 28;
reg saw_bad = 0, saw_reset = 0, held = 0;
always @(posedge clk) begin
    step <= step + 1;
    assume (rst == interrupt);
    assume (f_w == !pause_sys && f_r);
    assume (tx_frames_ready && sfd && !underrun);
    assume (cancel == (discard && step < 27));
    assume (stamps_ready == (step >= 29));
    assume (frames_valid == (step < 3 || step == 26 || step == 29));
    assume (frames_data[5:0] == (step == 0 ? 6'h3c :
            (discard && step == 26 ? 6'h3f : 6'h3e)));
    assume (payload == {69'd1,step});
    assume (time_rw[95:32] == 64'd1000 + step);
    if (rst) begin
        saw_reset <= owed && count != 0;
        saw_bad <= 0;
        held <= 0;
    end else begin
        if (f_w && bad_e) saw_bad <= 1;
        if (f_w && owed && !stamps_ready) held <= 1;
        cover (f_r && start && count > 1 && !hlast);
        cover (f_w && commit && ok_e && sfd_e && now != cap);
        cover (f_w && rewind && bad_e && count > 1);
        cover (f_w && held && stamps_valid && stamps_data[139:64] == {69'd1,7'd1});
        cover (f_w && saw_bad && stamps_valid && stamps_data[139:64] == {69'd1,7'd2});
        cover (f_w && saw_reset && stamps_valid && stamps_data[139:64] == {69'd1,7'd29});
    end
end
endmodule
