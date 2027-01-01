// SPDX-License-Identifier: Apache-2.0
// Short echo frames until backpressure reaches the input. Cover only.
reg [5:0] step=0;
reg tail=0;
(* anyconst *) reg immediate;
always @(posedge clk_net) begin
    step<=step+1;
    if (i6p_rx_ready) tail<=!tail;
    assume (!rst_net && !reserve && !ndres_rx_valid && !u6m_rx_valid && !u6p_rx_valid);
    assume (!ut6r_rx_valid && !ut6p_rx_valid);
    assume (i6m_rx_valid && i6p_rx_valid);
    assume (i6m_rx_data=={128'd1,128'd2,8'd58,16'd8,8'd64,129'd0});
    assume (i6p_rx_data==(tail ? {32'd0,6'h3e} : {32'h80007fba,6'h3c}));
    assume (a6r_tx_ready==(immediate || step>=13) && a6p_tx_ready);
end
endmodule
