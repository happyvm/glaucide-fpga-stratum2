// SPDX-License-Identifier: Apache-2.0
// P02 count5 == 0 and no Ethernet packet selected on this lane.
wire drained4 = !obligation && !selected;
always @(posedge clk_net) if (!rst_net) begin
    if (drained4) begin
        assert (!uarb4_st && udp4_tx_st == 0);
        assert (!arb4_st && !a4r_rx_valid && a4r_tx_ready);
        assert (!ip_open);
    end
    cover (drained4 && q4_rx_valid == 0 && cq4_rx_valid && !reserve);
end
