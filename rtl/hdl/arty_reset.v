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
  output wire rst_tx
);
  wire lock_reset;
  arty_local_reset u_lock (.clk(clk_sys), .request(!locked), .rst(lock_reset));

  localparam [7:0] HOLD_CYCLES = 8'd160;
  reg [7:0] seq = 8'd0;
  reg startup_hold = 1'b1;
  always @(posedge clk_sys) begin
    if (lock_reset) begin
      seq <= 8'd0;
      startup_hold <= 1'b1;
    end else begin
      if (seq != HOLD_CYCLES) seq <= seq + 8'd1;
      startup_hold <= (seq != HOLD_CYCLES);
    end
  end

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

  // The system reset synchronizer catches even a short loss of lock.
  // Send the resulting registered startup hold directly to the MII
  // synchronizers, which hold a request while their own clocks are stopped.
  arty_local_reset u_rx (.clk(clk_rx), .request(startup_hold), .rst(rst_rx));
  arty_local_reset u_tx (.clk(clk_tx), .request(startup_hold), .rst(rst_tx));
endmodule
