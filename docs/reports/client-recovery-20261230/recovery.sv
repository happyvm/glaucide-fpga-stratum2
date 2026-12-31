// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module recovery;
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
`ifdef GLAUCIDE_SEPARATE_PHY_RESET
    .rst_phy(rst),
`endif
    .clk(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .rst(rst), .rst_net(rst), .rst_sync(rst), .rst_rx(rst), .rst_tx(rst),
    .rxd(symbol[3:0]), .rx_dv(symbol[4]), .rx_er(1'b0), .mdio_i(1'b1),
    .txd(txd), .tx_en(tx_en)
  );

  integer stage = 0, ticks = 0, cycle = 0, slot = 0;
  always @(negedge tx) begin
    cycle = cycle + 1;
    if (!rst && tx_en === 1'bx) $fatal(1, "unknown TX_EN");
    if (tx_en) $display("TX %0d %0d %0d %x", stage, ticks, cycle, txd);
  end
  always @(posedge tx) if (!rst && dut.und) $fatal(1, "MII underrun");

  `define C dut.core.client
  always @(posedge net) if (!rst) begin
    if (`C.send_s) $display("EV %0d %0d sample %0d",stage,ticks,`C.ix);
    if (`C.send_x) $display("EV %0d %0d miss %0d",stage,ticks,`C.ix);
    if (`C.fail && `C.give_up) $display("EV %0d %0d cap %0d",stage,ticks,`C.ix);
    if (`C.send_l4 || `C.send_l6) $display("EV %0d %0d lookup %0d",stage,ticks,`C.ix);
    if (`C.send_v4 || `C.send_v6) $display("EV %0d %0d resolve %0d",stage,ticks,`C.ix);
    if (`C.send_q4 || `C.send_q6) $display("EV %0d %0d poll %0d",stage,ticks,`C.ix);
  end

  task automatic feed(input string path);
    integer fd, n;
    begin
      fd = $fopen(path, "r");
      if (!fd) $fatal(1, "missing MII stimulus");
      @(negedge rx);
      while (!$feof(fd)) begin
        n = $fscanf(fd, "%h\n", symbol);
        if (n != 1) $fatal(1, "invalid MII stimulus");
        @(negedge rx);
      end
      symbol = 0;
      $fclose(fd);
      repeat (160) @(negedge rx);
    end
  endtask
  task automatic wait_tx;
    begin
      repeat (700) @(negedge rx);
      if (tx_en) $fatal(1, "transmission crossing phase boundary");
    end
  endtask
  // Advance the clock before the actual timestamp feeds to RX, TX and the client.
  task automatic advance(input [31:0] n);
    begin
      @(negedge clk);
      ticks = ticks + n;
      dut.core.clock.acc = dut.core.clock.acc + {6'b0, n, 58'b0};
      wait_tx();
    end
  endtask
  task automatic boot;
    begin
      rst = 1;
      ticks = 0;
      repeat (32) @(negedge rx);
      rst = 0;
      wait_tx();
      if (slot != 0) begin
        advance(16);
      end
    end
  endtask

  integer i;
  initial begin
    if ($test$plusargs("v6")) slot = 1;
    boot();
    for (i = 1; i < 8; i = i + 1) begin
      advance(2);
    end
    stage = 1;
    advance(128);
    feed("gateway-a.hex");
    advance(2);

    if (!$test$plusargs("warm")) $finish;
    feed("warm.hex");
    wait_tx();

    // Same gateway IP, a new unicast MAC and no more answers at A.
    stage = 2;
    feed("gateway-b.hex");
    for (i = 0; i < 8; i = i + 1) begin
      advance((i < 3) ? 128 : 4096);
    end

    // A comes back, then an independent cold restart with B only.
    stage = 3;
    advance(4096);
    if ($test$plusargs("reply")) feed("return.hex");
    wait_tx();
    stage = 4;
    boot();
    feed("gateway-b.hex");
    advance(2);
    if ($test$plusargs("reply")) feed("restart.hex");
    wait_tx();
    $finish;
  end
endmodule
