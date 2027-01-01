// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Passive observations of application-visible state at each NET clock.
module notice_watch;
  `define N4 arty_channels_tb.dut.core.errors4
  `define N6 arty_channels_tb.dut.core.errors6
  always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
    if (`N4.notice)
      $display("X02 NOTICE %0d 4 %h %h %h %h %h %h", $time, `N4.error_count,
               `N4.last_kind, `N4.last_info, `N4.last_local, `N4.last_remote, `N4.last_ports);
    if (`N6.notice)
      $display("X02 NOTICE %0d 6 %h %h %h %h %h %h", $time, `N6.error_count,
               `N6.last_kind, `N6.last_info, `N6.last_local, `N6.last_remote, `N6.last_ports);
  end
endmodule
