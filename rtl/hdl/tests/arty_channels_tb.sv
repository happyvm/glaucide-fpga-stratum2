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
`ifdef GLAUCIDE_SEPARATE_PHY_RESET
    .rst_phy(rst),
`endif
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
  // The mixed trace must actually exercise every producer whose packet
  // invariants are checked by CHECK_METADATA, including upstream traffic.
  `define TOOK(chan) (dut.core.chan``_tx_valid && dut.core.chan``_tx_ready)
  reg [33:0] seen = 0;
  always @(posedge net)
    if (!rst) seen <= seen | {
      `TOOK(ipv6_rx.h), `TOOK(ipv6_rx.i), `TOOK(i6m), `TOOK(u6m), `TOOK(open6m),
      `TOOK(n4m), `TOOK(n6m), `TOOK(s4m), `TOOK(s6m), `TOOK(c4m), `TOOK(c6m),
      `TOOK(cm), `TOOK(rm), `TOOK(q4), `TOOK(q6), `TOOK(cq4), `TOOK(cq6),
      `TOOK(uq4), `TOOK(uq6), `TOOK(ie6r), `TOOK(ic6r), `TOOK(ut6r), `TOOK(a6r),
      `TOOK(arpm), `TOOK(v4m), `TOOK(v6m), `TOOK(h0), `TOOK(h1), `TOOK(h2),
      `TOOK(i4m), `TOOK(u4m), `TOOK(ie4r), `TOOK(ut4r), `TOOK(a4r)
    };
  `undef TOOK

  task automatic feed(input string path);
    fd = $fopen(path, "r");
    if (!fd) $fatal(1, "missing %s", path);
    while (!$feof(fd)) begin
      n = $fscanf(fd, "%h\n", symbol);
      if (n != 1) $fatal(1, "invalid MII stimulus");
      @(negedge rx);
    end
    $fclose(fd);
    symbol = 0;
  endtask

  initial begin
    repeat (12) @(negedge rx);
    rst = 0;
    repeat (50) @(negedge rx);
    feed("mii.hex");
    repeat (1800) @(negedge rx);
    if ($test$plusargs("upstream")) begin
      // Advance the polling clock past slot 1 and the neighbour retry
      // interval. Keep the actual MII clocks and all handshakes running.
      force dut.core.client.time_rw = 96'd1 << 62;
      repeat (750) @(negedge rx);
      feed("neighbors.hex");
      repeat (500) @(negedge rx);
      if ($test$plusargs("all_slots"))
        force dut.core.client.time_rw = 96'd1 << 64;
      else
        force dut.core.client.time_rw = 96'd1 << 63;
      repeat (1100) @(negedge rx);
      feed("late.hex");
      repeat (1000) @(negedge rx);
      release dut.core.client.time_rw;
    end
    if ($test$plusargs("cover_all") && &seen !== 1'b1)
      $fatal(1, "incomplete metadata coverage %b", seen);
    $finish;
  end
endmodule
