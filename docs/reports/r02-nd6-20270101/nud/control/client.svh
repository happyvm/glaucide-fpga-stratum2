// SPDX-License-Identifier: Apache-2.0
// Local ledger for four independent IPv6 resolution intentions.
wire f_step = time_rw[15:0] != last_epoch;
wire [3:0] f_en = {up3_en,up2_en,up1_en,up0_en} & {4{active}};
wire [3:0] f_slot = 4'b0001 << ix;
wire [3:0] f_owned = {
    up3_v6 && h3 == nd_resolve_data, up2_v6 && h2 == nd_resolve_data,
    up1_v6 && h1 == nd_resolve_data, up0_v6 && h0 == nd_resolve_data
};
wire [3:0] f_old = nd_unreachable | nd_failed;
wire f_drain = nd_active != 0 && nd_result != 0;
wire f_expired = s_v6 && f_old[ix];
wire f_routed = s_v6 && s_addr[127:118] != 10'h3fa &&
                (!gua_valid || s_addr[127:64] != local_gua[127:64]) && s_addr != gateway6;
wire f_host = f_routed && nd_rsp_data[49] && !nd_rsp_data[0];
wire f_stop = f_host && nd_checked[ix] && nd_settle == 0;
wire f_drop = got && (f_expired || f_stop);
wire [3:0] f_clear = (f_step ? 4'hf : ~f_en)
    | ((w_dis || w_deny || (got && found) || f_drop) ? f_slot : 4'd0)
    | (w_rate ? server_slots : 4'd0);
wire [3:0] f_pending = (nd_waiters |
    ((got && s_v6 && (!nd_rsp_data[49] || f_host) && !f_expired) ? f_slot : 4'd0)) & ~f_clear;
wire [3:0] f_error = nd_result[1] && !nd_stale ? nd_active & f_pending : 4'd0;
wire [3:0] f_answer = nd_result[0] && !nd_stale ? nd_active & f_pending : 4'd0;
wire [3:0] f_restart = nd_resolve_valid ? f_owned : 4'd0;
reg f_past = 0;
always @(posedge clk_net) begin
    f_past <= 1;
    assert (nd_used == (req6_valid && req6_ready));
    assert ((nd_unreachable & nd_failed) == 0);
    assert ((nd_waiters & f_old) == 0);
    assert (!nd_stale || nd_active != 0);
    assert (!nd_unreachable || nd_settle == 3);
    assert (!nd_settle || !nd_active);
    assert (!nd_resolve_valid || (!nd_active && !nd_settle && !f_expired));
    assert (!nd_resolve_valid || (nd_resolve_ready && f_owned[ix]));
    assert (nd_retire == f_drop);
    assert (needs_router == f_routed);
    assert (host_only == f_host);
    assert (!s_v6 || found == (nd_rsp_data[49] && !f_host && !f_expired));
    assert (!s_v6 || rmac == nd_rsp_data[48:1]);
    assert (!(got && f_host) || (!found && (f_drop || nd_join[ix])));
    assert (!(got && f_stop) || (nd_retire && !nd_resolve_valid));
    assert (!(got && s_v6 && !f_routed && !f_expired && nd_rsp_data[49]) || found);
    assert (!f_drop || (!found && !nd_resolve_valid && fl_we && !fl_wd[1] && tm_we));
    assert (!f_drop || (tm_wd[95:64] == now_t && lwt_next == (f_sent ? 5 : 0)));
    if (f_past && !$past(rst_net)) begin
        assert (nd_active == ($past(nd_resolve_valid) ? $past(f_owned) :
                              $past(f_drain) ? 4'd0 : $past(nd_active)));
        assert (nd_stale == $past(nd_active != 0 && !f_drain && (f_step || nd_stale)));
        assert (nd_settle == ($past(f_drain) ? 3 : ($past(nd_settle) >> 1)));
        assert (nd_unreachable == $past(f_error));
        assert (nd_checked == $past((nd_checked | f_answer) & ~f_clear & ~f_restart));
        assert (nd_failed == $past(f_old & ~f_clear));
        assert (nd_waiters == $past(f_pending & ~(f_drain ? nd_active : 4'd0)));
        assert (((nd_waiters | f_old) & $past(f_clear)) == 0);
        assert (!($past(nd_stale || f_step || nd_result == 1) && nd_unreachable));
        assert (!($past(nd_unreachable) && nd_unreachable));
        assert (!$past(f_drain) || (nd_active == 0 && !nd_resolve_valid));
    end
end
endmodule
