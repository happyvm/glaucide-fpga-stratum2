// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Additional passive root alongside the original leap.sv monitor.
module path_events;
  `define UUT arty_channels_tb.dut.core
  always @(posedge arty_channels_tb.clk) if (!arty_channels_tb.rst) begin
    if (`UUT.rx_path.egress.is_sfd) $display("EV %0d capture",$time);
    if (`UUT.tx_path.store.send && |`UUT.tx_path.store.stamps_data[127:64])
      $display("STAMP %0d %0d",`UUT.tx_path.store.stamps_data[127:64],`UUT.tx_path.store.stamp);
    if (`UUT.tx_path.store.rewind) $display("EV %0d rewind",$time);
    if (`UUT.tx_path.store.commit && `UUT.tx_path.store.ntp)
      $display("EV %0d commit_ntp",$time);
  end
  always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
    if (`UUT.server.consume) $display("EV %0d consume",$time);
    if (`UUT.server.send_m) $display("EV %0d meta",$time);
    if (`UUT.rp_tx_valid && `UUT.rp_tx_ready && `UUT.rp_tx_data[1]) begin
      if (`UUT.rp_tx_data[0]) $display("EV %0d abort",$time);
      else $display("EV %0d ready",$time);
    end
  end
  always @(posedge arty_channels_tb.tx) if (!arty_channels_tb.rst && arty_channels_tb.dut.und)
    $fatal(1,"MII underrun");
endmodule
