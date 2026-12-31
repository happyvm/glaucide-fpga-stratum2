// SPDX-License-Identifier: Apache-2.0
  reg [15:0] queued_q;
  reg hold_q = 0;
  always @(posedge net) if (!rst) begin
    queued_q <= dut.core.lat.queued;
    hold_q <= dut.core.route.reserve;
    if (hold_q != dut.core.route.reserve)
      $display("COL HOLD %0d %d",$time,dut.core.route.reserve);
    if (dut.core.route.take)
      $display("COL META %0d %0d %0d",$time,dut.core.route.ahead,dut.core.route.setup);
    if (dut.core.client.send_qUPSTREAM) $display("COL OFFER %0d",$time);
    if (dut.core.client.got) $display("COL LOOK %0d %d",$time,dut.core.client.found);
    if (dut.core.uarbUPSTREAM.t1)
      $display("COL POLL %0d %d %d %d",$time,dut.core.route.reserve,dut.core.uarbUPSTREAM.poll,dut.core.udpUPSTREAM_tx.is_out);
    if (dut.core.uarb4.t0 || dut.core.uarb6.t0) $display("COL REPLY %0d",$time);
    if (dut.core.udpUPSTREAM_tx.take_r)
      $display("COL UDP %0d %d",$time,dut.core.udpUPSTREAM_tx.req_data[31:16]);
    if (dut.core.udpUPSTREAM_tx.send_o && dut.core.udpUPSTREAM_tx.o_last)
      $display("COL LAST %0d",$time);
    if (dut.core.body_len != 0) $display("COL BODY %0d %d",$time,dut.core.body_len);
    if (dut.core.server.send_o && dut.core.server.at40)
      $display("COL FREEZE %0d %d %d",$time,queued_q,dut.core.route.reserve);
    if (dut.core.client_present) begin
      if (!dut.core.client.confirmed || dut.core.client.stamp_slot!=0)
        $fatal(1,"unexpected completion");
      $display("COL CONFIRM %0d %h",$time,dut.core.client.tx_stamp);
    end
  end
endmodule
