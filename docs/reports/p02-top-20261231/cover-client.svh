// SPDX-License-Identifier: Apache-2.0
always @(posedge clk_net) if (!rst_net) begin
  cover (send_l4);
  cover (send_q4);
  cover (changed && is_lkp && cancel_poll && arp_lookup_ready);
  cover (changed && is_lwt && lookup_done && cancel_poll);
  cover (changed && is_req && cancel_poll && req4_ready);
end
