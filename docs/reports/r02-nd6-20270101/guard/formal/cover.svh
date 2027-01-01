// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) begin
    cover (nd_held == 3 && nd_result == 1 && nd_flight && !f_edge);
    cover (nd_held == 3 && nd_flight && nd_resolve_valid && ix == 2);
    cover (nd_held == 3 && nd_active == 4 && ndres_rx_valid && nd_flight && f_edge);
    cover (nd_held == 3 && nd_active == 4 && ndres_rx_ready && !nd_flight);
    cover (nd_held == 4 && nd_flight && res0 == 8 && res1 == 8);
end
endmodule
