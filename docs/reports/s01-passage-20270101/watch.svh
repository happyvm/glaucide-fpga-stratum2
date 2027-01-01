// SPDX-License-Identifier: Apache-2.0
  wire [2:0] lane_fire={dut.core.h2_rx_valid && dut.core.h2_rx_ready,
                        dut.core.h1_rx_valid && dut.core.h1_rx_ready,
                        dut.core.h0_rx_valid && dut.core.h0_rx_ready};
  integer blocked[3], longest[3];
  initial for (int j=0;j<3;j++) begin blocked[j]=0; longest[j]=0; end
  always @(posedge net) if (!rst) begin
    if (!$onehot0(lane_fire) || (|lane_fire)!=dut.core.eh_tx_valid
        || lane_fire[0]!=grants[4]) $fatal(1,"lane");
    if (|lane_fire || |winners[3:2])
      $display("PATH %0d %0d %0d %0d",$time,lane_fire,winners[3:2],grants[3:2]);
    for (int j=0;j<3;j++) begin
      blocked[j]=free_port[j+2] ? 0 : blocked[j]+1;
      if (blocked[j]>longest[j]) longest[j]=blocked[j];
    end
  end
  final $display("GAPS %0d %0d %0d",longest[0],longest[1],longest[2]);
