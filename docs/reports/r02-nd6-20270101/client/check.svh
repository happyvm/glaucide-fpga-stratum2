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
wire f_drop = got && f_expired;
wire [3:0] f_clear = (f_step ? 4'hf : ~f_en)
    | ((w_dis || w_deny || (got && found) || f_drop) ? f_slot : 4'd0)
    | (w_rate ? server_slots : 4'd0);
wire [3:0] f_pending = (nd_waiters |
    ((got && s_v6 && !nd_rsp_data[48] && !f_expired) ? f_slot : 4'd0)) & ~f_clear;
wire [3:0] f_error = nd_result[1] && !nd_stale ? nd_active & f_pending : 4'd0;
reg f_past = 0;
always @(posedge clk_net) begin
    f_past <= 1;
    assert ((nd_unreachable & nd_failed) == 0);
    assert ((nd_waiters & f_old) == 0);
    assert (!nd_stale || nd_active != 0);
    assert (!nd_unreachable || nd_settle == 3);
    assert (!nd_settle || !nd_active);
    assert (!nd_resolve_valid || (!nd_active && !nd_settle && !f_expired));
    assert (!nd_resolve_valid || (nd_resolve_ready && f_owned[ix]));
    assert (nd_retire == f_drop);
    assert (!f_drop || (!found && !nd_resolve_valid && fl_we && !fl_wd[1] && tm_we));
    assert (!f_drop || (tm_wd[95:64] == now_t && lwt_next == (f_sent ? 5 : 0)));
    if (f_past && !$past(rst_net)) begin
        assert (nd_active == ($past(nd_resolve_valid) ? $past(f_owned) :
                              $past(f_drain) ? 4'd0 : $past(nd_active)));
        assert (nd_stale == $past(nd_active != 0 && !f_drain && (f_step || nd_stale)));
        assert (nd_settle == ($past(f_drain) ? 3 : ($past(nd_settle) >> 1)));
        assert (nd_unreachable == $past(f_error));
        assert (nd_failed == $past(f_old & ~f_clear));
        assert (nd_waiters == $past(f_pending & ~(f_drain ? nd_active : 4'd0)));
        assert (((nd_waiters | f_old) & $past(f_clear)) == 0);
        assert (!($past(nd_stale || f_step || nd_result == 1) && nd_unreachable));
        assert (!($past(nd_unreachable) && nd_unreachable));
        assert (!$past(f_drain) || (nd_active == 0 && !nd_resolve_valid));
    end
end
endmodule
