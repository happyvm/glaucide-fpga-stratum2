// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Passive root. No forced signals. Sample handshakes before the clock update.
module ip_watch;
  `define TBIP arty_channels_tb
  `define COREIP arty_channels_tb.dut.core
  `define RX4 `COREIP.ipv4_rx.core
  `define RX6 `COREIP.ipv6_rx.core
  `define CLOSED6 `COREIP.unreachable6
  always @(posedge `TBIP.net) if (!`TBIP.rst) begin
    if (`RX4.take_h)
      $display("X02 IP %0d 4 %h %h %h %h", $time, `RX4.outer_proto, `RX4.len,
               {`RX4.atomic_udp,`RX4.im_valid,`RX4.um_valid}, `RX4.ipv6_fragment);
    if (`RX6.take_h)
      $display("X02 IP %0d 6 %h %h %h %h", $time, `RX6.outer_proto, `RX6.len,
               {`RX6.atomic_udp,`RX6.im_valid,`RX6.um_valid}, `RX6.ipv6_fragment);
    if (`CLOSED6.take && `CLOSED6.ports && !`CLOSED6.open_w)
      $display("X02 CLOSED %0d %h %h %h", $time, `CLOSED6.dport, `CLOSED6.capture, `CLOSED6.cooldown);
    if (`CLOSED6.finish)
      $display("X02 VERIFY %0d %h", $time, `CLOSED6.verified);
    if (`CLOSED6.send_m)
      $display("X02 ERROR6 %0d", $time);
  end
endmodule
