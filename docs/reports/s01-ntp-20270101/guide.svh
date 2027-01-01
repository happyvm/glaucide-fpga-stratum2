// SPDX-License-Identifier: Apache-2.0
// Local reachability and negative checks only. Short abstract datagrams
// exercise backpressure and rotation faster than the top's 12-word payloads.
(* anyconst *) reg first;
reg finish_echo=0;
reg [5:0] ticks=0;
always @(posedge clk_net) begin
    ticks<=ticks+1;
    assume (!rst_net && !reserve && !ndres_rx_valid && !u6m_rx_valid && !u6p_rx_valid);
    assume (!cq6_rx_valid && !cy6_rx_valid);
    assume (q6_rx_valid==(ticks==0 || ticks==10));
    assume (y6_rx_valid==uarb6_st && y6_rx_data==38'h3e);
    assume (i6m_rx_valid==(first ? ticks==0 : (arb6_rr && udp6_tx_st==6)));
    assume (i6p_rx_valid==(i6m_rx_valid || finish_echo));
    assume (i6p_rx_data[1]==finish_echo);
    finish_echo<=i6m_rx_valid && !first;
    assume (i6m_rx_data[152:137]==8 && !i6m_rx_data[80]);
    assume (i6p_rx_data[37:6]==32'h80000000 && i6p_rx_data[5:2]==15 && !i6p_rx_data[0]);
    assume (a6r_rx_data[23:8]==(ticks<20 ? 12 : 8));
    assume (h2_rx_ready && p2_rx_ready==selected);
end
endmodule
