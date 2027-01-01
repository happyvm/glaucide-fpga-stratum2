// SPDX-License-Identifier: Apache-2.0
// Standalone client. The selected watcher is constant but otherwise arbitrary.
(* anyconst *) reg [1:0] f_watch;
wire [3:0] f_left = f_watch == 0 ? res0 : f_watch == 1 ? res1 :
                    f_watch == 2 ? res2 : res3;
wire [3:0] f_free = {res3 == 0,res2 == 0,res1 == 0,res0 == 0};
wire [3:0] f_owned = {
    up3_v6 && h3 == nd_resolve_data, up2_v6 && h2 == nd_resolve_data,
    up1_v6 && h1 == nd_resolve_data, up0_v6 && h0 == nd_resolve_data
};
wire [3:0] f_res_arm = {arm3,arm2,arm1,arm0};
wire f_load = nd_held[f_watch] || f_res_arm[f_watch];
// Exact distance to zero in NET cycles absent further loads.
wire [26:0] f_remaining = !f_left ? 0 : {f_left,23'd0} - res_div;
reg [26:0] f_floor = 0;
reg f_past = 0;
always @(posedge clk_net) begin
    f_past <= 1;
    if (rst_net) f_floor <= 0;
    else if (nd_held[f_watch]) f_floor <= 27'd58720256;
    else if (f_floor) f_floor <= f_floor - 1;
    assert (f_left <= 8);
    assert (f_floor <= f_remaining);
    assert (!f_floor || !nd_resolve_valid || ix != f_watch);
    assert (eligible == (nd_waiters & f_free));
    assert (!eligible || !nd_turn || eligible[ix]);
    assert (eligible != (4'b0001 << ix) || nd_turn);
    assert (!nd_resolve_valid || (f_owned[ix] && nd_group == f_owned));
    assert (!nd_resolve_valid || (f_free[ix] && !nd_busy && !nd_settle));
    if (f_past && !$past(rst_net)) begin
        assert (nd_held == $past(nd_flight ? (nd_held ? nd_held : nd_active) : 0));
        assert (res_div == $past(res_div) + 23'd1);
        if ($past(f_load)) begin
            assert (f_left == 8);
            assert (f_remaining > 27'd58720256 && f_remaining <= 27'd67108864);
        end else begin
            assert (f_remaining == ($past(f_remaining) ? $past(f_remaining)-1 : 0));
        end
    end
end
endmodule
