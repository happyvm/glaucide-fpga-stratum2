// SPDX-License-Identifier: Apache-2.0
  // Synthesize the passage to the end of one ARP retry interval before the
  // measured RX burst. All network and NTP clocks run at normal rate thereafter.
  integer countdown;
  reg [95:0] deadline;
  initial begin
    if (!$value$plusargs("countdown=%d",countdown)) $fatal(1,"no countdown");
    repeat(12) @(negedge rx);
    rst=0;
    repeat(800) @(negedge rx);
    feed("gateway.hex");
    repeat(500) @(negedge rx);
    @(negedge clk);
    if (dut.core.client.m_fl[0][9:6]!==1 || !dut.core.client.m_fl[0][1])
      $fatal(1,"expected one unresolved poll, flags=%h",dut.core.client.m_fl[0]);
    deadline={dut.core.clock.acc[95:90],dut.core.client.m_tm[0][31:0]+32'd2,58'd0};
    dut.core.clock.acc=deadline-countdown*96'h2af31dc461;
    $display("COL TIME %0d %h",$time,dut.core.clock.acc);
    repeat ($test$plusargs("edge") ? 14 : 12) @(negedge rx);
    feed("request.hex");
    repeat($test$plusargs("echo") ? 3800 : 950) @(negedge rx);
    $display("COL END %0d %h %h %h",$time,dut.core.client.m_t1[0],
             dut.core.client.m_org[0],dut.core.client.awaiting_tx);
    $finish;
  end
  reg [15:0] queued_q;
  integer held_cycles=0;
  reg hold_q=0;
  always @(posedge net) if (!rst) begin
    queued_q<=dut.core.lat.queued;
    hold_q<=dut.core.route.reserve;
    if (dut.core.route.reserve) held_cycles<=held_cycles+1;
    if (hold_q && !dut.core.route.reserve) $display("COL RELEASE %0d %d",$time,held_cycles);
    if (dut.core.route.take) $display("COL META %0d",$time);
    if (dut.core.client.send_q4) $display("COL OFFER %0d",$time);
    if (dut.core.client.got)
      $display("COL LOOK %0d %d",$time,dut.core.client.found);
    if (dut.core.uarb4.t1) $display("COL POLL %0d %d",$time,dut.core.route.reserve);
    if (dut.core.uarb4.t0 || dut.core.uarb6.t0) $display("COL REPLY %0d",$time);
    if (dut.core.body_len!=0) $display("COL BODY %0d %d",$time,dut.core.body_len);
    if (dut.core.server.send_o && dut.core.server.at40)
      $display("COL FREEZE %0d %d %d",$time,queued_q,dut.core.route.reserve);
    if (dut.core.client_present) begin
      if (!dut.core.client.confirmed || dut.core.client.stamp_slot!=0)
        $fatal(1,"unexpected completion");
      $display("COL CONFIRM %0d %h",$time,dut.core.client.tx_stamp);
    end
  end
endmodule
