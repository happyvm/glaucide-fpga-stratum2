// SPDX-License-Identifier: Apache-2.0
// From the registered decision through all retirements, including an
// arbitrary stall in the PollMiss sink or a concurrent stamp/epoch change.
wire [3:0] dead = {dd3,dd2,dd1,dd0};
wire [3:0] bit_cs = 4'b0001 << cs;
wire [3:0] good = server_slots & ~dead;
wire denial = is_miss && kd;
wire sending = req4_valid || req6_valid || pay4_valid || pay6_valid ||
    arp_lookup_valid || nd_lookup_valid || arp_resolve_valid || nd_resolve_valid;
wire [3:0] live = {m_fl[3][0],m_fl[2][0],m_fl[1][0],m_fl[0][0]};
reg [3:0] must_stop=0, expected_set=0;
reg check = 0;
reg [15:0] expected_epoch;
always @(posedge clk_net) begin
    must_stop <= rst_net ? 0 :
        ((dead & ~(w_dis ? slot_bit : 4'd0)) | (w_deny ? slot_bit : 4'd0));
    expected_set <= !rst_net && denial ?
        server_slots & ~(miss_ready ? bit_cs : 4'd0) : 0;
    expected_epoch <= miss_epoch;
    check <= !rst_net && denial;
    assert (dead == must_stop);
    assert (!(|(awaiting_tx & tx_anchor)));
    if (is_chk && auth && kod) assert (anchored && !tx_pending);
    assert (!(|(dead & (awaiting_tx | tx_anchor | live))));
    assert (!(|(server_slots & dead)));
    if (is_rx && hit || is_chk || is_verify || is_verify_done) assert (good[cs]);
    if (is_lwt || is_req || is_pay || is_sign) assert (!dd_s);
    if (is_lkp || is_lwt || is_req || is_pay || is_sign) assert (!kr && !kd);
    if (sending) assert (!dd_s);
    if (is_miss && (kr || kd)) assert (good[cs] && (kr != kd));
    if (denial) begin
        assert (miss_ready == miss_valid && !take_m && !sending && !w_dl && !w_rebase);
        if (miss_valid) assert (miss_data == {1'b1,miss_epoch,cs});
    end
    if (check) begin
        assert (server_slots == expected_set);
        if (|expected_set) assert (denial && miss_epoch == expected_epoch);
        else assert (is_scan);
    end
end
endmodule
