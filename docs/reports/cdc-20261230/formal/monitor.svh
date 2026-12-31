// SPDX-License-Identifier: Apache-2.0
// Observe the actual input clock levels on the formal global time grid.
// A counter records up to three rising edges since lock_reset was last
// high. Accept only a *pre-edge* reset sample at edge three or later.
reg f_valid = 0;
reg [1:0] f_rx_edges = 0, f_tx_edges = 0;
reg f_rx_seen = 0, f_tx_seen = 0;
reg f_pending = 0;
reg [1:0] f_due = 0;
always @($global_clock) begin
  f_valid <= 1;
  if (!locked) f_pending <= 1;

  if (f_valid) begin
    // A single sampled loss (even entirely between SYS edges) must
    // reach both local reset stages on subsequent SYS rising edges.
    if (!$past(clk_sys) && clk_sys) begin
      f_pending <= !locked;
      f_due <= {f_due[0], f_pending};
      if (|f_due) assert(lock_reset);
      if ($past(lock_reset)) begin
        assert(startup_hold && phy_hold && seq == 0);
        assert(!rx_ready && !tx_ready);
      end else begin
        if ($past(seq) == 8'd160 && $past(rx_ready) && $past(tx_ready))
          assert(!startup_hold);
        assert(phy_hold == ($past(seq) != 8'd160));
        if ($past(seq) < 8'd160) assert(seq == $past(seq) + 1);
        else                     assert(seq == 8'd160);
      end
      assert(rst_phy == $past(phy_hold));
      assert(rst_sys == $past(startup_hold));
    end

    if (!$past(clk_net) && clk_net) assert(rst_net == $past(startup_hold));
    if (!$past(clk_sync) && clk_sync) assert(rst_sync == $past(startup_hold));
    if (!$past(lock_reset) && !lock_reset) begin
      if (($past(rst_net) && !rst_net) || ($past(rst_sync) && !rst_sync))
        assert(f_rx_seen && f_tx_seen);
    end

    if (lock_reset || $past(lock_reset)) begin
      f_rx_edges <= 0;
      f_tx_edges <= 0;
      f_rx_seen <= 0;
      f_tx_seen <= 0;
    end else begin
      if (!$past(clk_rx) && clk_rx) begin
        if (f_rx_edges < 3) f_rx_edges <= f_rx_edges + 1;
        if (f_rx_edges >= 2 && $past(rst_rx)) f_rx_seen <= 1;
      end
      if (!$past(clk_tx) && clk_tx) begin
        if (f_tx_edges < 3) f_tx_edges <= f_tx_edges + 1;
        if (f_tx_edges >= 2 && $past(rst_tx)) f_tx_seen <= 1;
      end
    end
  end

  // Before the first SYS sampling edge of lock_reset the old ready
  // level is still legitimate. The synchronous clear above flushes it.
  if (!lock_reset) begin
    if (rx_ready) assert(f_rx_seen);
    if (tx_ready) assert(f_tx_seen);
    if (!startup_hold) begin
      assert(f_rx_seen && f_tx_seen);
      assert(rx_ready && tx_ready);
      assert(!phy_hold && seq == 8'd160);
    end
    if (!rst_sys) assert(f_rx_seen && f_tx_seen && !rst_phy);
    if (startup_hold && f_rx_edges == 3) assert(f_rx_seen);
    if (startup_hold && f_tx_edges == 3) assert(f_tx_seen);
    if (startup_hold && f_rx_seen) assert(rst_rx);
    if (startup_hold && f_tx_seen) assert(rst_tx);
  end
end
