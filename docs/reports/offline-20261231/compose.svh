// SPDX-License-Identifier: Apache-2.0
wire net_phase, net_tick;
arty_top_core_lat schedule(.clk_net(net), .rst_net(net_reset),
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(rst),
    .route(64'd0), .signed_rw(1'b0), .body_rw(16'd0),
    .phase(net_phase), .tick(net_tick));

// Independent modulo-four reference. A simultaneous sampling edge
// reads the pre-edge count. Compare even during assertion of reset.
reg [1:0] edges = 0;
always @(posedge clk_tx) edges <= rst_tx ? 0 : edges + 1'b1;
reg [1:0] s0 = 0, s1 = 0, s2 = 0;
reg [2:0] n = 0;
always @(posedge clk) begin
    s0 <= rst ? 0 : edges;
    s1 <= rst ? 0 : s0;
    s2 <= rst ? 0 : s1;
end
always @(posedge net) n <= net_reset ? 0 : {n[1:0],edges[0]};
`ifdef REACH
reg seen_sys = 0, seen_net = 0;
always @(posedge clk) seen_sys <= !rst && (seen_sys || tick);
always @(posedge net) seen_net <= !net_reset && (seen_net || net_tick);
`endif
always @($global_clock) begin
    assert (phase == {^edges, edges[1]});
    assert (net_phase == edges[0]);
    assert (tick == (s1 != s2));
    assert (net_tick == (n[2] ^ n[1]));
    if (!hold && !rst && past && $past(rst)) begin
        assert (!tick && !s0 && !s1 && !s2);
        assert (!quiet && !lag && !last_tick_lag);
    end
end
