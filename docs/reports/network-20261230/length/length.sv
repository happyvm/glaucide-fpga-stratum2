// SPDX-License-Identifier: Apache-2.0
// Passive observations. Cases are spaced so all RX beats precede the next SFD.
`timescale 1ns/1ps
module lengths;
  `define TB_N01 arty_channels_tb
  `define DUT_N01 arty_channels_tb.dut
  `define CORE_N01 arty_channels_tb.dut.core
  integer packet = 0;
  always @(posedge `DUT_N01.rsfd) begin
    packet = packet + 1;
    $display("LENGTH %0d rx %0d",packet,$time);
  end
  `define MON(ch) if (`CORE_N01.ch``_tx_valid && `CORE_N01.ch``_tx_ready) \
      $display("LENGTH %0d %s %h",packet,`"ch`",`CORE_N01.ch``_tx_data);
  always @(posedge `TB_N01.net) if (!`TB_N01.rst) begin
    `MON(fcf)
    `MON(u4m) `MON(u4p) `MON(n4m) `MON(n4p) `MON(i4p)
    `MON(u6m) `MON(u6p) `MON(n6m) `MON(n6p) `MON(i6p)
    if (`CORE_N01.server.done)
      $display("LENGTH %0d decision %h",packet,{`CORE_N01.server.valid,`CORE_N01.server.go});
  end
  `undef MON
endmodule
