// SPDX-License-Identifier: Apache-2.0
reg [2:0] ok=0;
always @(posedge clk_sync)
  if (rst_sync) ok<=0;
  else begin
    ok<={ok[1:0],servo_synced && !time_rw[15] && stored_epoch==time_rw[15:0]};
    assert(!p1_ok || ok[0]);
    assert(!p2_ok || ok[1]);
    assert(!synced || ok[2]);
    assert(!(clock_leap==1 || clock_leap==2) || synced);
    cover(synced);
  end
endmodule
