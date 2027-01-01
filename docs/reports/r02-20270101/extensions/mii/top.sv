// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Split clocks and reset as in s01-calendar. No internal state is changed.
module calendar_tb;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  reg [4:0] symbol=0,feed[0:16383];
  integer words;
  wire tx_en;
  wire [3:0] txd;
  always #5 clk=!clk;
  always #20 tx=!tx;
  initial begin #2; forever #20 rx=!rx; end
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .tx_en(tx_en),.txd(txd));
  initial begin
    if (!$value$plusargs("words=%d",words) || words<=0 || words>16384) $fatal(1);
    $readmemh("mii.hex",feed,0,words-1);
    repeat (12) @(negedge rx);
    rst=0;
    for (integer j=0;j<words;j++) begin
      symbol=feed[j]; @(negedge rx);
    end
    symbol=0;
    repeat (2500) @(posedge rx);
    $display("RESULT %0d",words);
    $finish;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.server.rx_end)
      $display("RX %0d %b %b",dut.core.server.m_sport,
          dut.core.server.plain && dut.core.server.rx_valid,dut.core.server.start_verify);
    if (dut.core.server.send_o && dut.core.server.at40)
      $display("PAIR %0d %h %h",dut.core.server.m_sport,dut.core.server.m_rc,dut.core.server.t3);
  end
  `include "pins.svh"
