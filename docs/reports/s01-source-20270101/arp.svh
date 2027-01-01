// SPDX-License-Identifier: Apache-2.0
reg selected=0;
wire start_lane=h0_rx_valid && h0_rx_ready;
wire stop_lane=p0_rx_ready && p0_rx_valid && p0_rx_data[1];
always @(posedge clk_net) begin
    if (rst_net) selected<=0;
    else begin
        assume (!start_lane || !selected);
        assume (!p0_rx_ready || selected);
        selected<=start_lane || (selected && !stop_lane);
        @BALANCE@
        assert (!selected || p0_rx_valid);
        cover (selected && !p0_rx_ready && !p0_tx_ready);
        cover (stop_lane);
    end
end
endmodule
