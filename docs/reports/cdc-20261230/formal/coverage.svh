// Reachability only. This schedule is absent from the safety proof.
reg [9:0] tick = 0;
always @($global_clock) begin
  tick <= tick + 1;
  assume(locked == (tick != 376));
  assume(clk_sys == tick[0]);
  assume(clk_net == tick[1]);
  assume(clk_sync == tick[2]);
  assume(clk_rx == (tick[1] && (tick < 368 || tick >= 716)));
  assume(clk_tx == (tick[1] && (tick < 368 || tick >= 744)));
  if (tick == 366) cover(!rst_sys && !rst_net && !rst_sync && !rst_rx && !rst_tx);
  if (tick == 712) cover(!rst_phy && startup_hold && !rx_ready && !tx_ready);
  if (tick == 736) cover(!rst_phy && startup_hold && rx_ready && !tx_ready && rst_rx);
  if (tick == 790) cover(!rst_sys && !rst_net && !rst_sync && !rst_rx && !rst_tx);
end
