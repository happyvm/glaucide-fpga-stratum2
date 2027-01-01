// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) begin
  cover (rst_net && route_pending != 0);
  if (!rst_net) begin
    cover (finished && fcs_st == 0);
    cover (finished && fcs_st != 0);
    cover (finished && (arp_grant || control4 || control6 || poll4 || poll6));
    cover (route_pending != 0 && !out_ready);
    cover (poll4 && poll6 && control4 && control6 && arp_grant);
    cover (q4_tx_valid);
    cover (q6_tx_valid);
  end
end
