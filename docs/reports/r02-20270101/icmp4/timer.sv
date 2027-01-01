// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Inspect the registered counter after each rising NET edge. Only the two
// expiry tests deposit an earlier remainder, once, on a falling edge.
module error4_watch;
  `define QUIET4 arty_channels_tb.dut.core.unreachable4.cooldown
  `define ACTIVE4 arty_channels_tb.dut.core.unreachable4.active
  reg active = 0;
  integer remaining = 0;
  initial if (!$value$plusargs("remaining=%d", remaining)) remaining = 0;
  reg [22:0] prev = 0;
  reg shorten = 0;
  always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst)
    shorten <= remaining > 0 && `QUIET4 != 0 && arty_channels_tb.dut.core.ipv4_rx.core.take_h;

  always @(negedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
    if (!active && `ACTIVE4) $display("X02 START4 %0d", $time-10);
    if (active && !`ACTIVE4) $display("X02 LAST4 %0d", $time-10);
    active = `ACTIVE4;
    if (prev != 0) begin
      if (`QUIET4 !== prev - 1'b1) $fatal(1, "incorrect IPv4 cooldown decrement");
    end else if (`QUIET4 !== 0) begin
      if (`QUIET4 !== 23'd4999999) $fatal(1, "incorrect IPv4 cooldown load");
      $display("X02 RATE4 %0d %h", $time-10, `QUIET4);
    end
    if (shorten) begin
      if (remaining >= `QUIET4) $fatal(1, "invalid shortcut");
      $display("X02 SKIP4 %0d %h", $time, `QUIET4 - remaining);
      `QUIET4 = remaining[22:0];
      remaining = 0;
    end
    prev = `QUIET4;
  end
endmodule
