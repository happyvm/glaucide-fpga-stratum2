// SPDX-License-Identifier: Apache-2.0
// An enabled PeerStat cannot come exclusively from miss notifications.
reg [3:0] measured=0;
always @(posedge clk_sync) begin
  if (rst_sync) measured<=0;
  else begin
    if (take_s) measured<=(advance ? 4'b0 : measured) | (4'b1<<samples_data[363:362]);
    for (integer n=0;n<4;n=n+1)
      assert(!initialized[n] || !p_reach[n] || measured[n]);
    assert(s_idle || initialized[cp]);
    assert(!stats_valid || !stats_data[434] || measured[stats_data[436:435]]);
    assert(!stats_valid || stats_data[452:437]==epoch);
  end
end
endmodule
