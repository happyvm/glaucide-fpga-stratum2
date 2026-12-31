// SPDX-License-Identifier: Apache-2.0
// Catch a request even while the destination clock is stopped. Only the
// holding stages have asynchronous pins. Two D-only stages absorb the
// assertion crossing and ensure that the reset driving RAM controls can
// change only on a local clock edge.
module arty_local_reset (
  input  wire clk,
  input  wire request,
  output wire rst
);
  (* ASYNC_REG = "TRUE" *) reg [1:0] pending = 2'b11;
  (* ASYNC_REG = "TRUE", SHREG_EXTRACT = "NO" *) reg [1:0] local_reset = 2'b11;
  always @(posedge clk or posedge request) begin
    if (request) pending <= 2'b11;
    else         pending <= {pending[0], 1'b0};
  end
  always @(posedge clk) local_reset <= {local_reset[0], pending[1]};
  assign rst = local_reset[1];
endmodule

// Each lock loss invalidates the previous acknowledgement even when
// clk_mii is stopped. After the two arming stages, acknowledge only an
// edge on which every synchronous MII register actually sampled reset.
// Keep the acknowledgement until the next lock loss: clk_mii may stop
// in the middle of releasing its local reset.
module arty_reset_ack (
  input  wire clk_sys,
  input  wire clk_mii,
  input  wire lock_reset,
  input  wire rst_mii,
  output wire ready
);
  (* ASYNC_REG = "TRUE", SHREG_EXTRACT = "NO" *) reg [1:0] arm = 2'b00;
  always @(posedge clk_mii or posedge lock_reset) begin
    if (lock_reset) arm <= 2'b00;
    else            arm <= {arm[0], 1'b1};
  end

  // The acknowledgement also clears with a stopped clock. Release its
  // asynchronous clear synchronously via the two local arming stages.
  reg seen = 1'b0;
  always @(posedge clk_mii or negedge arm[1]) begin
    if (!arm[1])      seen <= 1'b0;
    else if (rst_mii) seen <= 1'b1;
  end

  (* ASYNC_REG = "TRUE", SHREG_EXTRACT = "NO" *) reg [1:0] sync_seen = 2'b00;
  always @(posedge clk_sys) begin
    if (lock_reset) sync_seen <= 2'b00;
    else            sync_seen <= {sync_seen[0], seen};
  end
  assign ready = sync_seen[1];
endmodule

module arty_reset (
  input  wire clk_sys,
  input  wire clk_net,
  input  wire clk_sync,
  input  wire clk_rx,
  input  wire clk_tx,
  input  wire locked,
  output wire rst_sys,
  output wire rst_net,
  output wire rst_sync,
  output wire rst_rx,
  output wire rst_tx,
  output wire rst_phy
);
  wire lock_reset;
  arty_local_reset u_lock (.clk(clk_sys), .request(!locked), .rst(lock_reset));

  wire rx_ready, tx_ready;
  arty_reset_ack u_rx_ack (
    .clk_sys(clk_sys), .clk_mii(clk_rx), .lock_reset(lock_reset),
    .rst_mii(rst_rx), .ready(rx_ready)
  );
  arty_reset_ack u_tx_ack (
    .clk_sys(clk_sys), .clk_mii(clk_tx), .lock_reset(lock_reset),
    .rst_mii(rst_tx), .ready(tx_ready)
  );

  localparam [7:0] HOLD_CYCLES = 8'd160;
  reg [7:0] seq = 8'd0;
  reg phy_hold = 1'b1;
  reg startup_hold = 1'b1;
  always @(posedge clk_sys) begin
    if (lock_reset) begin
      seq <= 8'd0;
      phy_hold <= 1'b1;
      startup_hold <= 1'b1;
    end else begin
      if (seq != HOLD_CYCLES) seq <= seq + 8'd1;
      phy_hold <= (seq != HOLD_CYCLES);
      startup_hold <= (seq != HOLD_CYCLES) || !rx_ready || !tx_ready;
    end
  end

  // PHY management must run on its original schedule even if the PHY
  // supplies neither MII clock until the end of its initialization.
  reg reset_phy_q = 1'b1;
  always @(posedge clk_sys) reset_phy_q <= phy_hold;
  assign rst_phy = reset_phy_q;

  // The MMCM clocks are related. STA covers the three leaves, and only
  // the slow-changing request crosses between them. The high fan-out
  // reset distribution then starts from a register in each own domain.
  // Leave the two busiest drivers intact for placement. Vivado groups
  // their loads by clock region (tools/vivado/reset_distribution.tcl).
  reg reset_sys_q = 1'b1;
  reg reset_net_q = 1'b1;
  (* MAX_FANOUT = 256 *) reg reset_sync_q = 1'b1;
  always @(posedge clk_sys)  reset_sys_q  <= startup_hold;
  always @(posedge clk_net)  reset_net_q  <= startup_hold;
  always @(posedge clk_sync) reset_sync_q <= startup_hold;
  assign rst_sys = reset_sys_q;
  assign rst_net = reset_net_q;
  assign rst_sync = reset_sync_q;

  // Both MII domains stay in reset through the common barrier. The
  // first clock to return cannot enqueue events while its peer is absent.
  arty_local_reset u_rx (.clk(clk_rx), .request(startup_hold), .rst(rst_rx));
  arty_local_reset u_tx (.clk(clk_tx), .request(startup_hold), .rst(rst_tx));
endmodule
