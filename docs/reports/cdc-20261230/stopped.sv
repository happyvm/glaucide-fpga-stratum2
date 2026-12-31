// SPDX-License-Identifier: Apache-2.0
// Replaces only the reset stimulus in four_mii.sv in a temporary directory.
  integer stop_mask;
  initial if ($test$plusargs("recover")) begin
    if (!$value$plusargs("stop=%d", stop_mask)) $fatal(1, "missing stop");
    @(negedge `TB4.rst);
    wait (`D4.server.time_rw[15] === 1'b1);
    if ($test$plusargs("recover_idle")) begin
      @(posedge `TB4.net);
      while (!`D4.server.done) @(posedge `TB4.net);
    end
    @(negedge `TB4.rx);
    `TB4.pause_rx = stop_mask[1];
    `TB4.locked = 0;
    $display("EV %0d reset_on", $time);
    fork
      begin
        @(negedge `TB4.tx);
        `TB4.pause_tx = stop_mask[0];
      end
      begin
        #12800;
        if (`D4.epoch_time.epoch !== 0 || `D4.server.time_rw[15:0] !== 0)
          $fatal(1, "generation survived common reset");
        if (`TB4.resets !== {3'b111, ~stop_mask[1:0]}) $fatal(1, "reset before restart");
        if (`TB4.reset_dut.u_rx.pending !== 3 || `TB4.reset_dut.u_tx.pending !== 3)
          $fatal(1, "lock loss not latched");
        `TB4.locked = 1;
        $display("EV %0d reset_off", $time);
      end
    join
    wait (`TB4.phy_reset === 1'b0);
    $display("EV %0d first_release", $time);
    // Keep clocks stopped past the end of PHY reset sequencing.
    #2000;
`ifdef ACK_BARRIER
    if (`TB4.dut.phy.rst !== 0 || `TB4.dut.phy.phase !== 0 ||
        (`TB4.dut.phy.tmr > 0) !== 1 || `TB4.dut.phy.pin_rstn !== 0)
      $fatal(1, "PHY reset timer must already run while core is held");
    if (`TB4.resets[4:2] !== 3'b111) $fatal(1, "early core release");
`else
    if (`TB4.resets !== 0) $fatal(1, "unexpected clocked reset");
`endif
    if (stop_mask[1] && `TB4.reset_dut.u_rx.pending !== 3) $fatal(1, "RX lost request");
    if (stop_mask[0] && `TB4.reset_dut.u_tx.pending !== 3) $fatal(1, "TX lost request");
    fork
      begin
        if (stop_mask[1]) begin
          if (stop_mask == 7) #1000;
          `TB4.pause_rx = 0;
          repeat (2) @(posedge `TB4.rx);
          #1; if (!`TB4.rst_rx) $fatal(1, "no RX reset");
`ifndef ACK_BARRIER
          repeat (2) @(posedge `TB4.rx);
          #1; if (`TB4.rst_rx) $fatal(1, "late RX release");
`endif
        end
      end
      begin
        if (stop_mask[0]) begin
          if (stop_mask == 3) #1000;
          `TB4.pause_tx = 0;
          repeat (2) @(posedge `TB4.tx);
          #1; if (!`TB4.rst_tx) $fatal(1, "no TX reset");
`ifndef ACK_BARRIER
          repeat (2) @(posedge `TB4.tx);
          #1; if (`TB4.rst_tx) $fatal(1, "late TX release");
`endif
        end
      end
    join
`ifdef ACK_BARRIER
    wait (`TB4.resets === 0);
`endif
    if (`TB4.resets !== 0) $fatal(1, "reset did not complete");
    $display("EV %0d last_release", $time);
  end
  `define STORE `D4.tx_path.store
  always @(posedge `TB4.clk) if (!`TB4.rst_sys) begin
    if (`STORE.commit || `STORE.ok_e || `STORE.bad_e || `STORE.send)
      $display("FIFO %0d %0d %0d %0d %0d %0d %0d %0d", $time,
          `STORE.cookie_wr, `STORE.cookie_rd, `STORE.commit, `STORE.ok_e,
          `STORE.bad_e, `STORE.send, `STORE.completed_cookie[63:0]);
  end
  // Observe the local resets. A combined reset may still mask events
  // in the inherited wire monitor after SYS has been released.
  reg [6:0] expected_wr = 0, expected_rd = 0;
  always @(posedge `TB4.clk) begin
    if (`TB4.rst_sys) begin
      expected_wr <= 0;
      expected_rd <= 0;
    end else begin
      if (`STORE.cookie_wr !== expected_wr || `STORE.cookie_rd !== expected_rd)
        $fatal(1, "cookie pointer diverged from observed transfers");
      if (`STORE.commit) expected_wr <= expected_wr + 1'b1;
      if (`STORE.ok_e || `STORE.bad_e) expected_rd <= expected_rd + 1'b1;
`ifdef ACK_BARRIER
      if (`TB4.rst && (`D4.rx_path.egress.is_sfd || `STORE.commit ||
                       `STORE.ok_e || `STORE.bad_e || `STORE.send))
        $fatal(1, "unexpected system event during partial release");
`endif
    end
  end
  final $display("FINAL %0d %0d", `STORE.cookie_wr, `STORE.cookie_rd);
  initial begin
    #600000;
    $fatal(1, "timeout during reset recovery");
  end
