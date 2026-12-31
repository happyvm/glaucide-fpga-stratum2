// SPDX-License-Identifier: Apache-2.0
  integer seconds;
  initial begin
    if (!$value$plusargs("seconds=%d",seconds)) $fatal(1,"no duration");
    repeat(12) @(negedge rx);
    rst=0;
    repeat(800) @(negedge rx);
    feed("gateway.hex");
    repeat(500) @(negedge rx);
    @(negedge tx);
    force tx = 0;
    @(negedge clk);
    // Expire the original neighbour lookup timer before the first poll.
    dut.core.clock.acc={dut.core.clock.acc[95:90],dut.core.client.m_tm[0][31:0]+32'd2,58'd0};
    repeat(1200) @(negedge net);
    if (!dut.core.client.awaiting_tx[0]) $fatal(1,"missing first poll");
    @(negedge clk);
    // Accelerate the NTP seconds only. No step notification or forced
    // change to the client state, Ethernet queues or completion path.
    dut.core.clock.acc = dut.core.clock.acc + {seconds[31:0],64'd0};
    repeat(2000) @(negedge net);
    $display("RESUME %0d %h",$time,dut.core.client.awaiting_tx);
    release tx;
`ifdef PROTOTYPE
    if ($test$plusargs("lost")) begin
      // Only the first SFD notification is lost. Advance the clock of the
      // experimental guard to just before each of two successive wraps.
      force dut.core.client.confirmed = 0;
      @(posedge dut.core.client_present);
      @(negedge dut.core.client_present);
      release dut.core.client.confirmed;
      repeat(2000) @(negedge net);
      if (dut.core.client.awaiting_tx !== 1) $fatal(1,"wrong pending slot");
      dut.core.client.progress = 19'h7fffe;
      repeat(100) @(negedge net);
      if (!dut.core.client.sampled[0] || dut.core.client.mature[0] || !dut.core.client.awaiting_tx[0])
        $fatal(1,"expired on first wrap");
      $display("FIRST %0d",$time);
      dut.core.client.progress = 19'h7fffe;
      repeat(10) @(negedge net);
      $display("SECOND %0d",$time);
      if ($test$plusargs("restart")) begin
        repeat(900) @(negedge net);
        if (dut.core.client.awaiting_tx[0]) $fatal(1,"early retry");
        @(negedge clk);
        dut.core.clock.acc = dut.core.clock.acc + (96'd127 << 58);
        repeat(900) @(negedge net);
        $display("LIMIT %0d",$time);
        @(negedge clk);
        dut.core.clock.acc = dut.core.clock.acc + (96'd1 << 58);
      end
    end
`endif
    repeat(3400) @(negedge rx);
    $display("STOP %0d %h",$time,dut.core.client.awaiting_tx);
    $finish;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.client.w_t40)
        $display("POLL %0d %x %h",$time,dut.core.client.slot_bit,dut.core.client.now_t);
    if (dut.core.client.w_dl)
        $display("EXPIRE %0d %x %h",$time,dut.core.client.slot_bit,dut.core.client.now_t);
    if (dut.core.client_present)
        $display("CONFIRM %0d %x %x",$time,dut.core.client.confirmed,dut.core.client.stamp_slot);
  end
endmodule
