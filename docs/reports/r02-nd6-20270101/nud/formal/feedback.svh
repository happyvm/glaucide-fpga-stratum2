// SPDX-License-Identifier: Apache-2.0
// Reuse the two generated instances and their registered channel as wired.
module feedback(input clk_net, rst_net, rst, nd_used, input [2:0] nud_status);
  wire used;
  wire [2:0] status;
// @PATH@
  reg f_valid = 0;
  always @(posedge clk_net) begin
    f_valid <= 1;
    assert (nud_event_tx_ready && nud_event_tx_valid);
    assert (nud_event_rx_ready == nud_event_rx_valid);
    if (!f_valid || $past(rst_net)) begin
      assert (!nud_event_rx_valid && {used,status} == 0);
    end else begin
      assert (nud_event_rx_valid && {used,status} == $past({nd_used,nud_status}));
    end
  end
endmodule
