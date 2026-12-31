// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Additional root over the split-clock Arty top. The only intervention is
// artificial backpressure at the write side of the NET -> SYS FIFO.
module mode_watch;
  `define M_TB arty_channels_tb
  `define M_CORE arty_channels_tb.dut.core
  `define M_S arty_channels_tb.dut.core.server
  `define M_F arty_channels_tb.dut.core.eth_tx.fcs
  `define M_W arty_channels_tb.dut.core.tx_path.store
  integer writes = 0, tails = 0;
  reg [37:0] held;
  reg blocking = 0;
  time launch_edge;
  reg [63:0] pin_time;
  always @(posedge `M_TB.tx) begin
    launch_edge = $time;
    pin_time = `M_CORE.clock.acc[95:32];
  end
  always @(negedge `M_TB.tx) if (!`M_TB.rst && `M_TB.dut.mii_tx.o_sfd)
    $display("X02 PIN %0d %h", launch_edge, pin_time);

  always @(posedge `M_TB.net) if (!`M_TB.rst) begin
    if (`M_S.send_o && `M_S.at40) begin
      writes <= writes + 1;
      $display("X02 MODE %0d %h %h", $time, `M_S.kod, `M_S.xl_used);
    end
    if (`M_CORE.route.take) $display("X02 ADMIT %0d", $time);
    if (`M_CORE.ef_tx_valid && `M_CORE.ef_tx_ready && `M_CORE.ef_tx_data[1]) begin
      tails <= tails + 1;
      if (!`M_F.finished) $fatal(1,"tail without release");
      $display("X02 FCS %0d %h %h %h %h", $time, `M_F.compare_t3, `M_F.real_time,
               `M_F.tail1 && `M_F.n2, `M_CORE.ef_tx_data);
    end
    if (`M_CORE.ef_rx_valid && `M_CORE.ef_rx_ready && `M_CORE.ef_rx_data[1])
      $display("X02 CROSS %0d %h %h", $time, `M_S.classic_t3, `M_CORE.ef_rx_data);
    if (blocking && (`M_CORE.ef_rx_valid !== 1'b1 || `M_CORE.ef_rx_ready !== 1'b0 ||
        `M_CORE.word_tx_cross.push !== 1'b0 || `M_CORE.ef_rx_data !== held))
      $fatal(1,"invalid ef stall");
  end
  always @(negedge `M_TB.net) if (!`M_TB.rst && writes > 0) begin
    $display("X02 REG %0d %h", $time, `M_S.classic_t3);
  end

  initial if ($test$plusargs("stall")) begin
    // First tail is boot traffic. Keep the end of response 2 at the head
    // of ef while response 3 is admitted and records its opposite mode.
    do @(negedge `M_TB.net); while (tails != 3 || !`M_CORE.ef_rx_valid || !`M_CORE.ef_rx_data[1]);
    held = `M_CORE.ef_rx_data;
    force `M_CORE.word_tx_cross.full = 1'b1;
    blocking = 1;
    $display("X02 BLOCK %0d %h", $time, held);
    do @(negedge `M_TB.net); while (writes != 3);
    repeat (6) @(negedge `M_TB.net);
    if (`M_S.classic_t3 !== !held[6]) $fatal(1,"missing inversion");
    blocking = 0;
    release `M_CORE.word_tx_cross.full;
    $display("X02 RELEASE %0d %h", $time, held);
  end

  always @(posedge `M_TB.clk) if (!`M_TB.rst) begin
    if (`M_W.commit) $display("X02 STORE %0d %h %h %h %h %h", $time,
        `M_W.frames_data, `M_W.classic, `M_W.timestamp, `M_W.lower, `M_W.cookie_wr);
    if (`M_W.sfd_e) $display("X02 HEAD %0d %h %h %h %h %h %h %h %h %h", $time,
        `M_W.cookie_rd, `M_W.target_head, `M_W.reply, `M_W.outside, `M_W.late, `M_W.missed,
        `M_W.reject_w, `M_W.pending, `M_W.elapsed);
  end
endmodule
