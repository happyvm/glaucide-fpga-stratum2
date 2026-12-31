// SPDX-License-Identifier: Apache-2.0
// Check the local publication and receiver interfaces independently. The
// receiver's input is arbitrary, so no synchrony or FIFO timing is assumed.
module epoch_status(
    input clk, rst,
`ifdef FULL_SELECTION_EPOCH
    input [508:0] selection,
`else
    input [493:0] selection,
`endif
    input valid, servo_synced,
    input [95:0] slow_time, input [63:0] corrected_at, input [7:0] precision,
    input [31:0] ref0, ref1, ref2, ref3,
    input send_ready,
    input [95:0] net_time, input [216:0] received, input receive_valid
);
  wire synced, ready, sending, accepted, out_sy;
  wire [1:0] leap;
  wire [7:0] stratum, out_st;
  wire [31:0] id, dl, ds;
  wire [63:0] ts;
  wire [216:0] sent;
  arty_top_core_sync_engine_state state(
    .clk_sync(clk), .rst_sync(rst), .rst(rst),
    .sel_data(selection), .sel_valid(valid), .sel_ready(ready),
    .time_rw(slow_time), .servo_synced(servo_synced),
    .corrected_at(corrected_at), .precision(precision),
    .peer_ref0(ref0), .peer_ref1(ref1), .peer_ref2(ref2), .peer_ref3(ref3),
    .synced(synced), .stratum(stratum), .leap(leap),
    .ref_id(id), .ref_ts(ts), .root_delay(dl), .root_disp(ds));
  arty_top_core_sync_status_send sender(
    .clk_sync(clk), .rst_sync(rst), .rst(rst), .time_rw(slow_time),
    .sy(synced), .st(stratum), .id(id), .id6(id), .ts(ts), .dl(dl), .ds(ds),
    .out_data(sent), .out_valid(sending), .out_ready(send_ready));
  arty_top_core_sync_status_receive receiver(
    .clk_net(clk), .rst_net(rst), .rst(rst), .time_rw(net_time),
    .inp_data(received), .inp_valid(receive_valid), .inp_ready(accepted),
    .out_sy(out_sy), .out_st(out_st));

  wire usable = valid && ready && selection[492] &&
                selection[297:290] >= 1 && selection[297:290] <= 14;
`ifdef FULL_SELECTION_EPOCH
  wire matching = usable && selection[508:493] == slow_time[15:0];
  wire refresh = matching && !slow_time[15];
`else
  wire matching = usable && selection[493] == slow_time[0];
  wire refresh = matching;
`endif
  reg [15:0] stored = 0, first = 0, second = 0, third = 0;
  reg [2:0] stale = 0, lost_after_four = 0;
  reg [3:0] quiet = 0, spent_refresh = 0;
  reg [1:0] stalled = 0;
  wire four = stored == 1 && slow_time[15:0] == 5;
  reg [24:0] held = 0;
  wire current = !net_time[15] && held[24:9] == net_time[15:0];
  wire masked_four = held[8] && held[24:9] == 1 && net_time[15:0] == 5;
`ifdef EPOCH_TX_GUARD
  localparam [7:0] GUARD_BIT = 8'h20;
`else
  localparam [7:0] GUARD_BIT = 8'h00;
`endif
  wire [7:0] masked_status = 8'd16 | (held[7:0] & GUARD_BIT);
  reg replacing = 0;
  always @(posedge clk) begin
    if (rst) begin
      stored <= 0;
      first <= 0;
      second <= 0;
      third <= 0;
      stale <= 0;
      quiet <= 0;
      spent_refresh <= 0;
      lost_after_four <= 0;
      stalled <= 0;
      held <= 0;
      replacing <= 0;
    end else begin
      if (refresh) stored <= slow_time[15:0];
      stale <= {stale[1:0], slow_time[15] || stored != slow_time[15:0]};
      quiet <= {quiet[2:0], !refresh};
      lost_after_four <= {lost_after_four[1:0], synced && &quiet && four};
      spent_refresh <= {spent_refresh[2:0], matching && slow_time[15:0] == 16'h8000};
      if (stale[2]) assert (!synced && (stratum & ~GUARD_BIT) == 16 && leap == 3);
      cover (&spent_refresh && !synced && stratum == 16);
      cover (lost_after_four[2] && &quiet && !synced && four);

      // Every discipline edge counts, even when publication stalls.
      first <= slow_time[15:0];
      second <= first;
      third <= second;
      stalled <= {stalled[0], !send_ready};
      assert (!send_ready || sending);
      if (sending && send_ready) assert (sent[216:192] == {third, synced, stratum});
      cover (sending && send_ready && &stalled && sent[216:201] == 1 && slow_time[15:0] == 5);

      assert (!receive_valid || accepted);
      if (receive_valid && accepted) held <= received[216:192];
      if (current) assert ({out_sy, out_st} == held[8:0]);
      else assert (!out_sy && out_st == masked_status);
`ifdef EPOCH_TX_GUARD
      // The guard is independent of the validity of the offset and LI.
      assert (out_st[5] == held[5]);
      cover (sending && send_ready && &stalled && sent[197]);
      cover (masked_four && held[5] && !out_sy && out_st == 8'h30);
      cover (current && held[5] && out_sy && out_st == 8'h22);
`endif
      replacing <= masked_four && receive_valid && accepted;
      cover (held[8] && held[24:9] == 16'h8000 && net_time[15:0] == 16'h8000 &&
             !out_sy && out_st == 16);
      cover (masked_four && !out_sy && out_st == 16);
      cover (replacing && current && out_sy && out_st == 2);
    end
  end
endmodule
