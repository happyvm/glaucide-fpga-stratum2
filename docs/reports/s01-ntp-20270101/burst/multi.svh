// SPDX-License-Identifier: Apache-2.0
  // The first resolution already missed at power-up. Age its retry time,
  // then the initial stagger of the three other slots on the same edge.
  initial if ($value$plusargs("due=%d",due) && due>=0) begin
    @(negedge rst);
    repeat(due) @(negedge net);
    dut.core.client.m_tm[0][31:0]=dut.core.client.now_t-32'd2;
    dut.core.client.m_tm[1][95:64]=dut.core.client.now_t-32'd16;
    dut.core.client.m_tm[2][95:64]=dut.core.client.now_t-32'd32;
    dut.core.client.m_tm[3][95:64]=dut.core.client.now_t-32'd48;
    $display("TIMERS %0d",$time);
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.client.send_q4) $display("OFFER %0d %0d",$time,dut.core.client.slot_bit);
    if (dut.core.poll4!=0)
      $display("POLL %0d %0d %0d %0d %0d %0d",$time,dut.core.udp4_tx.st,
        dut.core.tx_path.store.used,full,dut.core.ut4r_rx_valid,dut.core.arb4.st);
    if (dut.core.client.confirmed) $display("ACK %0d %0d %h",$time,dut.core.client.hits,dut.core.net_st_rx_data);
  end
