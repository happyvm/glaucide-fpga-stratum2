// SPDX-License-Identifier: Apache-2.0
  // Count every independent launch and the terminal body beats from reset,
  // including the initial neighbour solicitation. This workload has no abort.
  integer outstanding = 0;
  reg waiting = 0;
  always @(posedge net) begin
    if (rst) begin
      outstanding = 0;
      waiting <= 0;
    end else begin
      if (dut.core.route.track !== 1'b1 || dut.core.route.pending !== outstanding)
        $fatal(1,"bad outstanding admission count");
      if (dut.core.route.finished !== (dut.core.body_len != 0))
        $fatal(1,"unexpected abort or missing completion");
      if (dut.core.route.want && !waiting) $display("COL WANT %0d",$time);
      if (waiting && !dut.core.route.want) $fatal(1,"request withdrawn before admission");
      waiting <= dut.core.route.want && !dut.core.route.take;
      if (dut.core.route.take && (outstanding != 0 || dut.core.route.other))
        $fatal(1,"reply admitted alongside outstanding work");
      if ((dut.core.body_len != 0) && outstanding == 0) $fatal(1,"unmatched completion");
      outstanding = outstanding + dut.core.uarb4.t1 + dut.core.uarb6.t1
        + dut.core.route.control4 + dut.core.route.control6 + dut.core.route.arp
        + dut.core.route.take - (dut.core.body_len != 0);
    end
  end
  final $display("COL OUTSTANDING %0d", outstanding);
