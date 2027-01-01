// SPDX-License-Identifier: Apache-2.0
`define ST dut.core.tx_path.store
  wire blocked = `ST.frames_valid && !`ST.frames_ready;
  reg old_blocked=0, old_ef=0, old_full=0;
  always @(posedge clk) if (!rst) begin
    if (`ST.rb != `ST.rs_n) $display("RETURN %0d %0d",$time,`ST.rs_n);
    if (blocked != old_blocked) $display("SYS %0d %0d",$time,blocked);
    if (full && !old_full) $display("FILLED %0d %0d",$time,`ST.depth);
    if (blocked && !full && !(`ST.cookie_full && `ST.frames_data[1]))
      $fatal(1,"unknown stall");
    if (blocked && !full) begin
      if (`ST.busy || (`ST.cptr-`ST.rptr)!=11'd1008) $fatal(1,"cookie wait");
      $display("COOKIE %0d",$time);
    end
    old_blocked<=blocked;
    old_full<=full;
  end
  always @(posedge tx) if (!rst && `ST.snd) $display("READ %0d %0d",$time,`ST.rptr);
  always @(posedge net) if (!rst) begin
    if (dut.core.ef_tx_ready && dut.core.ef_tx_valid) $display("SENT %0d",$time);
    if (!dut.core.ef_tx_ready != old_ef) $display("EF %0d %0d",$time,!dut.core.ef_tx_ready);
    if (want && !reserve && full)
      $display("SAMPLE %0d %0d %0d %0d",$time,`ST.depth,`ST.wptr-`ST.cptr,pending);
    old_ef<=!dut.core.ef_tx_ready;
  end
`undef ST
