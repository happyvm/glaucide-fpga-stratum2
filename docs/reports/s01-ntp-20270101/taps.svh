// SPDX-License-Identifier: Apache-2.0
  always @(posedge net) if (!rst) begin
    if (dut.core.rm_tx_valid) $display("META %0d",$time);
    if (dut.core.rp_tx_valid && dut.core.rp_tx_data[1])
      $display("LASTRP %0d %0d",$time,dut.core.rp_tx_data[0]);
    if (dut.core.client.w_t40) $display("ARM %0d %0d",$time,dut.core.client.armed);
    if (dut.core.client.anchors!=0)
      $display("ANCHOR %0d %0d",$time,dut.core.client.anchors);
    if (dut.core.client.lost) $fatal(1,"lost poll");
    if (take || |grants || dut.core.uq4_tx_valid || dut.core.uq6_tx_valid ||
        dut.core.ut4r_tx_valid || dut.core.ut6r_tx_valid)
      $display("STEPS %0d %0d %0d %0d %0d %0d %0d %0d %0d",$time,take,grants,
        {dut.core.uq6_tx_valid,dut.core.uq4_tx_valid},
        {dut.core.ut6r_tx_valid,dut.core.ut4r_tx_valid},full,dut.core.tx_path.store.used,
        dut.core.udp4_tx.st,dut.core.udp6_tx.st);
    if (take && (dut.core.udp4_tx.st!=0 || dut.core.udp6_tx.st!=0 ||
        dut.core.ut4r_rx_valid || dut.core.ut6r_rx_valid || dut.core.h1_rx_valid ||
        dut.core.h2_rx_valid)) $fatal(1,"predecessor");
    if ((dut.core.ut4r_tx_valid && !dut.core.ut4r_tx_ready) ||
        (dut.core.ut6r_tx_valid && !dut.core.ut6r_tx_ready)) $fatal(1,"IP space");
  end
