// SPDX-License-Identifier: Apache-2.0
// Observe each command as a pair (all matching slots, full next-hop).
wire [3:0] f_free = {res3 == 0,res2 == 0,res1 == 0,res0 == 0};
wire [3:0] f_owned = {
    up3_v6 && h3 == nd_resolve_data, up2_v6 && h2 == nd_resolve_data,
    up1_v6 && h1 == nd_resolve_data, up0_v6 && h0 == nd_resolve_data
};
wire f_sfd = nd_flight && f_edge;
reg [3:0] f_group = 0, f_snapshot = 0;
reg [127:0] f_addr = 0, f_snapshot_ip = 0;
reg [1:0] f_origin = 0;
reg f_past = 0;

// The arbitrary slot is watched across all overlapping resolutions.
// Keep the lower bound even if another destination is confirmed first.
(* anyconst *) reg [1:0] f_watch;
wire [3:0] f_left = f_watch == 0 ? res0 : f_watch == 1 ? res1 :
                    f_watch == 2 ? res2 : res3;
wire [26:0] f_remaining = !f_left ? 0 : {f_left,23'd0} - res_div;
reg [26:0] f_debt = 0;
always @(posedge clk_net) begin
    f_past <= 1;
    if (nd_resolve_valid) begin
        f_origin <= ix;
        f_group <= f_owned;
        f_addr <= nd_resolve_data;
    end
    if (f_final) begin
        f_snapshot <= f_group;
        f_snapshot_ip <= f_addr;
    end
    if (rst_net) f_debt <= 0;
    else if (f_sfd && f_snapshot[f_watch]) f_debt <= 27'd58720256;
    else if (f_debt) f_debt <= f_debt - 1;
    assert (f_debt <= 27'd58720256 && f_left <= 8);
    assert (nd_held[f_watch] || f_debt <= f_remaining);
    assert (!f_debt || !nd_resolve_valid || ix != f_watch);
    assert (!f_debt || !ndres_rx_valid || f_origin != f_watch);
    assert (!ndres_rx_valid || !nd_held[f_origin]);
    assert (!nd_resolve_valid || (f_owned[ix] && nd_group == f_owned));
    assert (nd_resolve_ready);
    assert (!f_busy || !ndres_rx_valid);
    assert ((nd_active != 0) == (f_busy || ndres_rx_valid));
    assert (!nd_active || nd_active == f_group);
    assert (!ndres_rx_valid || ndres_rx_data == f_addr);
    assert (!f_busy || f_busy_ip == f_addr);
    assert (!nd_settle || !nd_active);
    assert (!nd_flight || !ndres_rx_ready);
    assert (!f_final || (f_busy && !nd_flight && !nd_result && f_sent_ip == f_addr));
    assert (!nd_flight || f_snapshot_ip == f_sent_ip);
    assert (!nd_flight || !f_busy || nd_active == f_snapshot);
    assert (!nd_flight || nd_held || f_busy);
    assert (!nd_held || nd_held == f_snapshot);
    assert (!(nd_held && f_busy) || nd_held == nd_active);
    assert (f_busy || nd_settle || !(nd_held & f_free));
    assert (!nd_resolve_valid || !nd_held[ix]);
    assert (!nd_resolve_valid || !nd_flight || !f_snapshot[ix]);
    if (f_past && !$past(rst_net)) begin
        assert (nd_flight == $past(f_final || (nd_flight && !f_edge)));
        assert (!$past(f_sfd) || (nd_held && nd_held == $past(f_snapshot)));
        assert ($past(nd_flight) || !nd_held);
    end
end
endmodule
