// SPDX-License-Identifier: Apache-2.0
// Reachability and negative checks only. One local echo header, then
// a missing RX word. Alternatively let an IPv6 UDP descriptor through.
(* anyconst *) reg mode;
reg [5:0] step=0;
always @(posedge clk_net) begin
    step<=step+1;
    assume (!rst_net && !reserve && !ndres_rx_valid && !u6m_rx_valid && !u6p_rx_valid);
    assume (!cq6_rx_valid && !cy6_rx_valid && !y6_rx_valid);
    assume (q6_rx_valid==(step==0 && mode));
    assume (i6m_rx_valid==(step==0 && !mode));
    assume (i6p_rx_valid==i6m_rx_valid);
    assume (i6m_rx_data[152:137]==16 && !i6m_rx_data[80]);
    assume (i6p_rx_data=={32'h80000000,6'h3c});
    assume (a6r_rx_data[23:8]==16);
    assume (h2_rx_ready);
    assume (p2_rx_ready==(selected && step!=5));
end
endmodule
