// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Side-band observer only. The existing leap bench preloads the clock once.
module diag;
  `define CLIENT arty_channels_tb.dut.core.client
  `define ARP arty_channels_tb.dut.core.arp
  `define TXA arty_channels_tb.dut.core.tx_arb
  `define ETH arty_channels_tb.dut.core.eth_tx
  `define FCS arty_channels_tb.dut.core.eth_tx.fcs
  `define STORE arty_channels_tb.dut.core.tx_path.store
  always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
    if (`CLIENT.w_rebase) $display("D %0d rebase %0d", $time, `CLIENT.ix);
    if (`CLIENT.w_fire) $display("D %0d fire %0d", $time, `CLIENT.ix);
    if (`CLIENT.send_l4) $display("D %0d lookup %0d", $time, `CLIENT.ix);
    if (`CLIENT.send_v4) $display("D %0d resolve %0d", $time, `CLIENT.ix);
    if (`ARP.resolve_valid && `ARP.resolve_ready) $display("D %0d arp_in 0", $time);
    if (`ARP.hdr_valid && `ARP.hdr_ready) $display("D %0d arp_header 0", $time);
    if (`TXA.h1_valid) $display("D %0d pending 1", $time);
    if (`TXA.h2_valid) $display("D %0d pending 2", $time);
    if (`TXA.take_h) $display("D %0d grant %0d", $time, `TXA.winner);
    if (`TXA.end_w) $display("D %0d last %0d", $time, `TXA.gr);
    if (`TXA.end_w && `TXA.o_err) $display("D %0d bad_last %0d", $time, `TXA.gr);
    if (`TXA.is_pay && `TXA.pv && !`TXA.payload_ready)
      $display("D %0d blocked %0d", $time, `TXA.gr);
    if (`TXA.is_pay && !`TXA.pv) $display("D %0d empty %0d", $time, `TXA.gr);
    if (`TXA.pay_go) $display("D %0d word %0d", $time, `TXA.gr);
    if (`ETH.prefix.take_h) $display("D %0d prefix 0", $time);
    if (`ETH.prefix.st != 0 && !`ETH.p_tx_ready)
      $display("D %0d p_full %0d", $time, `ETH.prefix.st);
    if (`FCS.take && `FCS.pad && !`FCS.abort) $display("D %0d short %0d", $time, `FCS.total);
    if (`FCS.padding) $display("D %0d pad %0d", $time, `FCS.count);
    if (`FCS.fcs) $display("D %0d fcs %0d", $time, `FCS.count);
    if (`FCS.abort) $display("D %0d fcs_abort 0", $time);
  end
  always @(posedge arty_channels_tb.clk) if (!arty_channels_tb.rst && `STORE.rewind)
    $display("D %0d rollback %0d", $time, `STORE.wptr - `STORE.cptr);
endmodule
