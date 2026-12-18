// SPDX-License-Identifier: Apache-2.0
// Drive the complete split-clock RTL at MII pins. One input nibble per
// line, with RX_DV in bit 4. Log every transmitted nibble and its cycle.
`timescale 1ns/1ps
module arty_channels_tb;
  reg clk = 0, net = 0, sync = 0, rx = 0, tx = 0, rst = 1;
  always #5 clk = !clk;
  initial begin #5; forever #10 net = !net; end
  initial begin #15; forever #20 sync = !sync; end
  initial begin #2; forever #20 rx = !rx; end
  initial begin #8; forever #20 tx = !tx; end
  reg [4:0] symbol = 0;
  wire [3:0] txd;
  wire tx_en;
  arty_top dut(
    .clk(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .rst(rst), .rst_net(rst), .rst_sync(rst), .rst_rx(rst), .rst_tx(rst),
    .rxd(symbol[3:0]), .rx_dv(symbol[4]), .rx_er(1'b0), .mdio_i(1'b1),
    .txd(txd), .tx_en(tx_en)
  );

  integer cycle = 0;
  always @(negedge tx) begin
    cycle = cycle + 1;
    if (!rst && tx_en === 1'bx) $fatal(1, "unknown TX_EN");
    if (tx_en) $display("TX %0d %x", cycle, txd);
  end

  integer fd, n;
  initial begin
    fd = $fopen("mii.hex", "r");
    if (!fd) $fatal(1, "missing mii.hex");
    repeat (12) @(negedge rx);
    rst = 0;
    repeat (50) @(negedge rx);
    while (!$feof(fd)) begin
      n = $fscanf(fd, "%h\n", symbol);
      if (n != 1) $fatal(1, "invalid MII stimulus");
      @(negedge rx);
    end
    symbol = 0;
    repeat (1800) @(negedge rx);
    $finish;
  end
endmodule
