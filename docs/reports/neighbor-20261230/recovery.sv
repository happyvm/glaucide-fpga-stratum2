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
  integer seconds_net = 0, learned_at = 0, limit, lost;
  always @(negedge tx) begin
    cycle = cycle + 1;
    if (!rst && tx_en === 1'bx) $fatal(1, "unknown TX_EN");
    if (tx_en) $display("TX %0d %0d %0d %x", stage, ticks, cycle, txd);
  end
  always @(posedge tx) if (!rst && dut.und) $fatal(1, "MII underrun");

  `define C dut.core.client
  always @(posedge net) if (!rst) begin
    // Both caches run on clk_net, irrespective of the selected family.
`ifndef BEFORE
    if (dut.core.arp.age_div === 27'd49999999 &&
        dut.core.nbr.age_div === 27'd49999999) seconds_net = seconds_net + 1;
`endif
    if ((slot == 0 && dut.core.arp.commit) ||
        (slot == 1 && dut.core.nbr.learn_valid && dut.core.nbr.learn_ready)) begin
      $display("EV %0d %0d learned %0d",stage,ticks,slot);
      if (stage == 1) learned_at = seconds_net;
    end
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
  // Compress only the network divider phase. Each simulated whole
  // second still uses a real rising clk_net edge for the board logic.
  // Neither entry contents nor ages are read or written by this test.
  task automatic network_second;
`ifndef BEFORE
    integer before_tick;
    begin
      @(negedge net);
      before_tick = seconds_net;
      dut.core.arp.age_div = 27'd49999999;
      dut.core.nbr.age_div = 27'd49999999;
      @(posedge net);
      #1;
      if (dut.core.arp.age_div !== 0 || dut.core.nbr.age_div !== 0 ||
          seconds_net != before_tick + 1) $fatal(1, "network divider rollover");
    end
`else
    $fatal(1, "archived RTL has no network age divider");
`endif
  endtask

  // The client uses 1/64 s ticks. A finite limit intentionally decouples
  // those ticks from elapsed network seconds for three control experiments.
  task automatic advance(input [31:0] n);
    integer seconds_due;
    begin
      seconds_due = ((ticks + n) >> 6) - (ticks >> 6);
      repeat (seconds_due) begin
        if (seconds_net - learned_at < limit) network_second();
      end
      @(negedge clk);
      ticks = ticks + n;
      dut.core.clock.acc = dut.core.clock.acc + {6'b0, n, 58'b0};
      wait_tx();
      $display("AT %0d %0d %0d", stage, ticks, seconds_net);
    end
  endtask
  task automatic boot;
    begin
      rst = 1;
      ticks = 0;
      seconds_net = 0;
      learned_at = 0;
      repeat (32) @(negedge rx);
      rst = 0;
      wait_tx();
      if (slot != 0) begin
        advance(16);
      end
    end
  endtask

  task automatic answer_poll;
    integer token;
    begin
      // The driver reads the complete MII request from stdout, then
      // returns a frame echoing this poll's actual nonce and UDP port.
      $display("ASK %0d", stage);
      $fflush();
      if ($fscanf(32'h80000000, "%d", token) != 1 || token != stage)
        $fatal(1, "invalid response phase");
      feed("answer.hex");
    end
  endtask

  integer i;
  initial begin
    if ($test$plusargs("v6")) slot = 1;
    if (!$value$plusargs("limit=%d", limit)) $fatal(1, "missing network time limit");
    if (!$value$plusargs("lost=%d", lost)) $fatal(1, "missing count of lost responses");
    boot();
    for (i = 1; i < 8; i = i + 1) begin
      advance(2);
    end
    stage = 1;
    advance(128);
    feed("gateway-a.hex");
    advance(2);

    answer_poll();
    wait_tx();

    // Same gateway IP, a new unicast MAC and no more answers at A.
    stage = 2;
    feed("gateway-b.hex");
    for (i = 0; i < 4; i = i + 1) begin
      advance((i < 3) ? 128 : 4096);
    end
    advance(57 * 64); // 127 seconds after warm-up
    feed("gateway-b.hex");
    advance(64);      // 128 seconds after warm-up
    feed("gateway-b.hex");

    // Next poll due at 134 seconds. A stays silent in all renewal tests.
    stage = 3;
    advance(6 * 64);
    if (limit >= 128) begin
      // Lose one solicitation or all eight replies of this poll.
      if (lost == 1) advance(2);
      if (lost == 8) begin
        repeat (7) advance(2);
        advance(4096 - 14);
      end
      feed("gateway-b.hex");
      advance(2);
    end
    answer_poll();
    wait_tx();
    stage = 4;
    boot();
    feed("gateway-b.hex");
    advance(2);
    answer_poll();
    wait_tx();
    $finish;
  end
  initial #5000000 $fatal(1, "simulation timeout");
endmodule
