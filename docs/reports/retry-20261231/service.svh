// SPDX-License-Identifier: Apache-2.0
// The production counter counts observed edges, independent of NTP time.
wire tick_ref;
wire [18:0] count_ref;
arty_top_core_lat timing(
    .clk_net(clk_net), .rst_net(rst_net), .tx_period(tx_period),
    .tick(tick_ref), .progress(count_ref), .clk_tx(1'b0), .rst_tx(1'b0),
    .rst(1'b0), .route(64'd0), .signed_rw(1'b0), .body_rw(16'd0));
localparam W = 1 << WIDTH;
(* anyconst *) reg [1:0] i;
reg [WIDTH-1:0] start = 0;
reg [WIDTH+1:0] age = 0;
wire [WIDTH-1:0] counter = count_ref[WIDTH-1:0];
wire keep = awaiting_tx[i] && !retire[i] && !armed[i];
reg check_slot = 0;
reg [3:0] check_group = 0;
reg [31:0] retired_at;
always @(posedge clk_net) begin
    check_slot <= !rst_net && ix == i && awaiting_tx[i] && (w_dl || w_rebase);
    check_group <= !rst_net && tx_pending && (w_dl || w_rebase)
        ? {rate_set3[ix],rate_set2[ix],rate_set1[ix],rate_set0[ix]} : 0;
    retired_at <= time_rw[89:58];
    if (check_slot) assert (m_tm[i][95:64] == retired_at);
    if (check_group[0]) assert (rate_at0 == retired_at);
    if (check_group[1]) assert (rate_at1 == retired_at);
    if (check_group[2]) assert (rate_at2 == retired_at);
    if (check_group[3]) assert (rate_at3 == retired_at);
    if (rst_net) begin
        start <= 0;
        age <= 0;
    end else if (!keep) begin
        start <= counter + tick_ref;
        age <= 0;
    end else if (tick_ref && age < 2*W) age <= age + 1;
    assert (age <= 2*W);
    assert (!tx_mature[i] || (tx_sampled[i] && age > W));
    if (!tx_mature[i]) begin
        assert (age < 2*W);
        assert (age + start == {tx_sampled[i],counter});
    end
    if (ix == i && awaiting_tx[i]) begin
        assert (!can_expire || age > W);
        assert (age < 2*W || can_expire);
        assert (!(sc_dl_n || w_rebase || w_dl) || age > W);
        assert (!w_dl || !stamp_present);
        if (rebasing) assert (!w_fire && !sc_lkp && !sc_dl);
        if (w_dl || w_rebase) begin
            assert (tm_we && tm_wd[95:64] == now_t);
            assert (refresh[i] && retire[i]);
        end
        cover (!rst_net && w_dl && age == W+1);
        cover (!rst_net && w_rebase && age == 2*W);
        cover (!rst_net && rebasing && !can_expire && scan_decide && !sc_act);
        cover (!rst_net && stamp_present && scan_action[2] && scan_decide && !w_dl);
    end
end
endmodule
