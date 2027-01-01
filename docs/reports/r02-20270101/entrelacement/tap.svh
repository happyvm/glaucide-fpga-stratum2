// SPDX-License-Identifier: Apache-2.0
  always @(posedge net) if (!rst) begin
    if (dut.core.server.done && dut.core.server.go_n)
      $display("DEC %0d %0d %0d %h %h %h %0d %0d %0d %0d %0d",
        $time,dut.core.server.m_sport,dut.core.server.xl_lookup_slot,
        dut.core.server.m_rxts,dut.core.server.xl_floor,dut.core.server.xl_barrier,
        dut.core.server.xl_barred,dut.core.server.monotonic,dut.core.server.clock_ok,
        dut.core.server.consume,dut.core.server.stale);
    if (dut.core.server.record_stamp)
      $display("STAMP %0d %0d %h",$time,dut.core.server.stamp_tag,dut.core.server.tx_stamp);
    if (dut.core.server.save_ctx)
      $display("SAVE %0d %0d %h",$time,dut.core.server.xl_lookup_slot,dut.core.server.m_rxts);
    if (dut.core.server.send_o && dut.core.server.at40)
      $display("PAIR %0d %h %h",$time,dut.core.server.m_rc,dut.core.server.t3);
  end
  always @(posedge clk) if (!rst && dut.core.step_en)
    $display("STEP %0d %h",$time,dut.core.step);
