// SPDX-License-Identifier: Apache-2.0
// Receiver contract of tx_arb. It may ignore its selected lane indefinitely.
reg selected=0;
wire start_lane=h@H_rx_ready && h@H_rx_valid;
wire stop_lane=p@H_rx_ready && p@H_rx_valid && p@H_rx_data[1];
wire ip_open=ipv@F_tx_st==1 || ipv@F_tx_st==2;
wire udp_out=udp@F_tx_st==3;
wire collect=udp@F_tx_st==1;
wire preparing=udp@F_tx_st>=4;
wire ip_udp=arb@F_st && arb@F_gr;
wire waiting_control=arb@F_st && !arb@F_gr && a@Fp_tx_ready && !@C_rx_valid;
wire waiting_ntp=uarb@F_st && uy@F_tx_ready && !uarb@F_pv;
wire obligation=q@F_rx_valid || uq@F_rx_valid || (udp@F_tx_st!=0 && !udp_out) ||
                ut@Fr_rx_valid || a@Fr_rx_valid || h@H_rx_valid;
wire header_work=uq@F_tx_valid || uq@F_rx_ready || uy@F_tx_valid || uy@F_rx_ready ||
                 preparing || ut@Fr_tx_valid || a@Fr_tx_valid || h@H_tx_valid;
reg [1:0] rx_wait=0;
reg [2:0] expected_udp=0;
reg new_ip=0;
reg [1:0] new_arb=0, stalled=0;
reg [2:0] new_udp=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        selected<=0;
        new_ip<=0;
        expected_udp<=0;
        new_arb<=0;
        new_udp<=0;
        stalled<=0;
        rx_wait<=0;
    end else begin
        assume (!start_lane || !selected);
        assume (!stop_lane || selected);
        assume (!p@H_rx_ready || selected);
        // No malformed length or truncation in the profile considered.
        assume (!h@H_tx_valid || !ipv@F_tx_r_bad);
        assume (!ipv@F_tx_go || ipv@F_tx_end_len==a@Fp_rx_data[1]);
        selected<=start_lane || (selected && !stop_lane);
        if (expected_udp) assert (udp@F_tx_st==expected_udp);
        expected_udp<=preparing ? (udp@F_tx_st==6 ? 2 : udp@F_tx_st+1) : 0;
        new_ip<=h@H_tx_valid;
        new_arb<={new_arb[0],a@Fr_tx_valid};
        new_udp<={new_udp[1:0],ut@Fr_tx_valid};
        stalled<={stalled[0],waiting_control};
        assert (!ip_open || !ipv@F_tx_bad);
        assert (ipv@F_tx_st!=3 && udp@F_tx_st<=6);
        @BALANCE@
        rx_wait<={rx_wait[0],@ECHO && !i@Fp_rx_valid};
        @CHECK@
        assert (!waiting_control || rx_wait[@D]);
        if (!selected && !h@H_rx_valid && obligation)
            assert (header_work || waiting_ntp);
        if (selected && !p@H_rx_valid)
            assert (new_ip || new_arb[1] || new_udp[2] || stalled[1]);
        cover (!selected && !h@H_rx_valid && obligation && !header_work && waiting_ntp);
        cover (selected && !p@H_rx_valid && !new_ip && !new_arb[1] && !new_udp[2] && stalled[1]);
        cover (selected && p@H_rx_valid && !p@H_rx_ready);
    end
end
endmodule
