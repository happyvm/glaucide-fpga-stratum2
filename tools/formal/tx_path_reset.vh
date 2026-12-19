`ifdef FORMAL
  // Board reset remains active until both clock domains have observed it.
  // Safety is proved between reset episodes; clocks may pause independently.
  reg f_sys_reset_seen = 1'b0;
  reg f_tx_reset_seen = 1'b0;
  always @(posedge clk) if (rst) f_sys_reset_seen <= 1'b1;
  always @(posedge clk_tx) if (rst) f_tx_reset_seen <= 1'b1;
  always @($global_clock) begin
    assume (rst || (f_sys_reset_seen && f_tx_reset_seen));
    if (!$initstate && !$past(rst)) assume (!rst);
    cover (f_sys_reset_seen && f_tx_reset_seen && !rst);
  end
`endif
