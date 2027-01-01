// SPDX-License-Identifier: Apache-2.0
wire producer=icmp6_echo || icmp6_sending;
wire forwarding=unreachable6_control_active;
wire mux_busy=forwarding || unreachable6_sending;
wire slot=!mux_busy && ic6r_tx_ready;
wire ip_slot=!arb6_st && a6r_tx_ready;
wire in_front=icmp6_first && icmp6_echo_ok && i6m_rx_valid && i6p_rx_valid && !ndres_rx_valid;
wire [1:0] before_mux={1'b0,ie6r_rx_valid}+!ie6r_tx_ready;
wire [1:0] after_mux={1'b0,ic6r_rx_valid}+!ic6r_tx_ready;
reg [2:0] expected_ie=0, expected_ic=0;
reg held_ie=0, held_ic=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        expected_ie<=0;
        expected_ic<=0;
        held_ie<=0;
        held_ic<=0;
    end else begin
        @BALANCE@
        assert (!unreachable6_closed || unreachable6_tx_st==0);
        assert (!(forwarding && unreachable6_sending));
        if (!producer && ie6p_rx_valid)
            assert (!ie6p_tx_ready ? ie6p_tail[1] : ie6p_rx_data[1]);
        assert (before_mux==expected_ie && after_mux==expected_ic);
        expected_ie<=before_mux+ie6r_tx_valid-ie6r_rx_ready;
        expected_ic<=after_mux+ic6r_tx_valid-ic6r_rx_ready;
        assert (!held_ie || ie6r_rx_valid);
        assert (!held_ic || ic6r_rx_valid);
        held_ie<=ie6r_rx_valid && !ie6r_rx_ready;
        held_ic<=ic6r_rx_valid && !ic6r_rx_ready;
        assert (!ie6r_tx_valid || ie6r_tx_ready);
        assert (!ie6r_rx_ready || (ie6r_rx_valid && ic6r_tx_valid));
        assert (!ic6r_tx_valid || slot);
        assert (!ic6r_rx_ready || (ic6r_rx_valid && ip_slot));
        if (!ic6r_rx_valid && ip_slot) assert (slot);
        if ((in_front || icmp6_generating) && !ie6r_rx_valid && slot)
            assert (ie6r_tx_valid);
        cover (ic6r_rx_valid && !ic6r_tx_ready);
        cover (!ic6r_rx_valid && !slot);
        cover (in_front && !ie6r_tx_valid);
    end
end
endmodule
