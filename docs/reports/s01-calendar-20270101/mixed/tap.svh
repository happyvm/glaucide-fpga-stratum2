// SPDX-License-Identifier: Apache-2.0
  integer aborts=0;
  always @(posedge net) if (!rst) begin
    if (dut.core.rp_tx_valid && dut.core.rp_tx_data[1] && dut.core.rp_tx_data[0]) aborts++;
    if (dut.core.server.take_m) $display("REQUEST %0d %0d %0d",$time,dut.core.server.n_sport,dut.core.server.tx_guard);
    if (dut.core.rp_tx_valid && dut.core.rp_tx_data[1])
      $display("RP %0d %0d %0d",$time,dut.core.server.m_sport,dut.core.rp_tx_data[0]);
    if (reserve && |grants[4:2]) begin
      if (!dut.core.route.drain || dut.core.route.hold) $fatal(1,"outside drain");
      $display("DEFER %0d %0d",$time,grants);
    end
  end
  always @(posedge clk) if (!rst && dut.core.tx_path.store.commit) $display("COMMIT %0d",$time);
  always @(posedge tx) if (!rst && dut.und) $fatal(1,"underrun");
