// SPDX-License-Identifier: Apache-2.0
// Check the destination before any UDP dispatch (direct or atomic) and
// before unicast ICMP delivery. Group traffic must reach the ND parser.
wire f_allowed = (dst == ll && assigned[0])
              || (dst == gua && gv && assigned[1]);
always @(posedge clk_net) begin
  assert (own == (f_allowed && !em_data[185]));
  assert (!scan_frag || f_allowed);
  assert (!atomic_udp || f_allowed);
  assert (!um_valid || (f_allowed && !em_data[185]));
  assert (!im_valid || group_w || f_allowed);
  assert (!(valid && outer_proto == 58 && group_w) || to_i);
  assert (assigned != 0 || !um_valid);
  assert (assigned != 0 || !im_valid || group_w);
end
endmodule
