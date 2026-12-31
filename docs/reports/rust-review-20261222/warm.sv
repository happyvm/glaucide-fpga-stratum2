// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module warm;
  reg clk=0, sync=0, net=0, rx=0, tx=0, rst=1;
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin #8; forever #20 tx=!tx; end
  arty_top dut(
`ifdef GLAUCIDE_SEPARATE_PHY_RESET
    .rst_phy(rst),
`endif
    .clk(clk), .clk_rx(rx), .clk_tx(tx),
    .rst(rst), .rst_rx(rst), .rst_tx(rst),
`ifdef SPLIT
    .clk_net(net), .rst_net(rst), .clk_sync(sync), .rst_sync(rst),
`endif
    .rxd(4'd0), .rx_dv(1'b0), .rx_er(1'b0), .mdio_i(1'b1)
  );
  `define C dut.core.client
  integer i;
  initial begin
    #100;
    // Stale entries after a completed four-poll burst.
    for (i=0;i<4;i=i+1) begin
      `C.m_fl[i]=11'd36;
      `C.m_tm[i]={32'd384,32'd6,32'd0};
    end
    #400;
    rst=0;
    #1000;
    $finish;
  end
  reg seen=0;
`ifdef SPLIT
  wire local_clk=net;
`else
  wire local_clk=clk;
`endif
  always @(posedge local_clk) if (!rst) begin
    if (`C.w_dis) $display("clear %0d at %0d ns",`C.ix,$time);
    if (!seen && `C.active) begin
      seen <= 1;
      $display("first active %0d ns, flags %0d %0d %0d %0d",$time,`C.m_fl[0],`C.m_fl[1],`C.m_fl[2],`C.m_fl[3]);
    end
    if (`C.w_fire) $display("poll %0d at %0d ns, f_burst=%0d",`C.ix,$time,`C.f_burst);
  end
endmodule
