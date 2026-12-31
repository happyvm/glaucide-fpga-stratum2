// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Passive observations of input credits and committed frames in the split top.
module integrity_monitor;
  `define BENCH arty_channels_tb
  `define NETCORE arty_channels_tb.dut.core
  `define INGRESS arty_channels_tb.dut.core.rx_path.ingress
  `define EGRESS arty_channels_tb.dut.core.rx_path.egress
  `define STORE arty_channels_tb.dut.core.tx_path.store

  integer debits = 0, credits = 0, issues = 0, rewinds = 0;
  integer commits = 0, acks = 0, grants = 0, ends = 0;
  always @(posedge `BENCH.rx) if (!`BENCH.rst) begin
    if (`INGRESS.cred !== 16 + credits - debits)
      $fatal(1, "RX credit mismatch");
    if (`INGRESS.commit) debits = debits + 1;
    if (`INGRESS.tokens_valid && `INGRESS.tokens_ready) credits = credits + 1;
    if (`INGRESS.cut || `INGRESS.abort || `INGRESS.skip) $fatal(1, "unexpected RX loss");
  end
  always @(posedge `BENCH.clk) if (!`BENCH.rst) begin
    if (`EGRESS.give) issues = issues + 1;
    if (`STORE.commit) commits = commits + 1;
    if (`STORE.rewind) rewinds = rewinds + 1;
    if (`STORE.bad_e || `STORE.expire) $fatal(1, "unexpected TX cancellation");
    if (`NETCORE.stamp_tx_cross.complete) acks = acks + 1;
  end
  always @(posedge `BENCH.net) if (!`BENCH.rst) begin
    if (`NETCORE.route.track !== 1'b1) $fatal(1, "missing TX accounting");
    grants = grants + `NETCORE.route.started;
    if (`NETCORE.finished) ends = ends + 1;
    if (`NETCORE.fcs_tx_valid && `NETCORE.fcs_tx_ready)
      $display("STAMP %h", `NETCORE.fcs_tx_data);
    if (`NETCORE.fcf_tx_valid && `NETCORE.fcf_tx_ready)
      $display("WORD %h", `NETCORE.fcf_tx_data);
    if (`NETCORE.server.done && (`NETCORE.server.go_n || `NETCORE.server.go_k))
      $display("SERVE %h %h", `NETCORE.server.org, `NETCORE.server.go_k);
  end
  always @(posedge `BENCH.tx) if (!`BENCH.rst && `BENCH.dut.und !== 1'b0)
    $fatal(1, "underrun");
  final begin
    $display("COUNT %0d %0d %0d %0d %0d %0d %0d %0d",
             debits, issues, credits, grants, ends, rewinds, commits, acks);
    $display("IDLE %h %h %h %h %h %h %h", `INGRESS.cred,
        {`INGRESS.armed,`INGRESS.run,`INGRESS.skip,`INGRESS.pend},
        {`EGRESS.infr,`EGRESS.count,`EGRESS.owed},
        {`NETCORE.fcs.held,`NETCORE.route.pending}, `STORE.used, `STORE.depth,
        {`STORE.pend,`STORE.unres,`NETCORE.stamp_tx_cross.pending,`BENCH.tx_en});
  end
endmodule
