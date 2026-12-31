// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Passive second simulation root alongside arty_channels_tb.
module watch;
  `define TB arty_channels_tb
  `define CORE arty_channels_tb.dut.core
  `define STORE arty_channels_tb.dut.core.tx_path.store
  `define FIRE(port) (`CORE.port``_valid && `CORE.port``_ready)
  always @(posedge `TB.dut.rsfd) $display("EV %0d rx", $time);
  always @(posedge `TB.dut.tsfd) $display("EV %0d sfd", $time);
  always @(posedge `TB.net) if (!`TB.rst) begin
    if (`FIRE(rm_tx)) $display("EV %0d meta", $time);
    if (`FIRE(rp_tx) && `CORE.rp_tx_data[1]) $display("EV %0d ready", $time);
    if (`FIRE(ut4r_tx) || `FIRE(ut6r_tx)) $display("EV %0d udp", $time);
    if (`FIRE(ut4r_rx) || `FIRE(ut6r_rx)) $display("EV %0d ip", $time);
    if (`FIRE(ie4r_rx) || `FIRE(ic6r_rx)) $display("EV %0d echo", $time);
    if (`FIRE(ep_tx) && `CORE.ep_tx_data[1]) $display("EV %0d eth_end", $time);
    if (`FIRE(h1_tx)) $display("EV %0d hdr4", $time);
    if (`FIRE(h2_tx)) $display("EV %0d hdr6", $time);
    if (`FIRE(h1_rx)) $display("EV %0d eth4", $time);
    if (`FIRE(h2_rx)) $display("EV %0d eth6", $time);
    if (`FIRE(ef_tx) && `CORE.ef_tx_data[1]) $display("EV %0d fcs", $time);
  end
  always @(posedge `TB.clk) if (!`TB.rst) begin
    if (`STORE.commit) $display("EV %0d commit %d", $time, `STORE.ntp);
    if (`STORE.send)
      $display("EV %0d done %0d %0d", $time, `STORE.stamps_data[127:64], `STORE.stamp);
    if (`STORE.full || `STORE.cookie_full || `STORE.rewind) $fatal(1, "full or aborted");
  end
  always @(posedge `TB.tx) if (!`TB.rst) begin
    if (`STORE.hq_e) $display("EV %0d publish", $time);
    if (`STORE.start) $display("EV %0d start", $time);
    if (`TB.dut.und) $fatal(1, "MII underrun");
  end
endmodule
