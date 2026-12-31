// SPDX-License-Identifier: Apache-2.0
// Independent scoreboard inside a local proof copy of the generated server.
// Reconstruct staleness from handshakes and time inputs. The decision check
// additionally observes done/go, independently of the output and cache checks.
reg [15:0] ref_epoch = 0;
reg ref_stale = 0, ref_unlocked = 0;
reg same_four = 0, refused = 0;
reg spent_at_take = 0;
reg packet = 0, t3_seen = 0, reject = 0;
reg [4:0] beat = 0;
wire got4 = meta4_valid && meta4_ready;
wire got6 = meta6_valid && meta6_ready;
wire [15:0] incoming_epoch = got4 ? meta4_data[15:0] : meta6_data[15:0];
wire out_word = reply_valid && reply_ready;
wire end_word = out_word && reply_data[1];
wire differs = time_rw[15] || ref_epoch != time_rw[15:0];
wire delta_four = ref_epoch == 1 && time_rw[15:0] == 5;
`ifdef EPOCH_TX_GUARD
wire guard_now = stratum[5];
reg guarded_request = 0, guard_in_sign = 0, guarded_stall = 0;
wire guard_seen = guarded_request || guard_now;
`else
wire guard_now = 0, guard_seen = 0;
`endif
// The ordinary request would be allowed, except for a mismatch by four
// already present at metadata transfer and unchanged through the decision.
wire refused_four = done && same_four && delta_four && valid_w && allowed && !go && !guard_seen;
wire unlocked = !synced || stratum[5:0] == 0 || stratum[5:0] >= 16;
always @(posedge clk_net) begin
  if (rst_net) begin
    ref_epoch <= 0;
    same_four <= 0;
    spent_at_take <= 0;
    refused <= 0;
    ref_stale <= 0;
    ref_unlocked <= 0;
    packet <= 0;
    t3_seen <= 0;
    reject <= 0;
    beat <= 0;
`ifdef EPOCH_TX_GUARD
    guarded_request <= 0;
    guard_in_sign <= 0;
    guarded_stall <= 0;
`endif
  end else begin
`ifdef EPOCH_TX_GUARD
    // A one-cycle inhibit counts even with no transfers, for example
    // between signing the last T3 word and emitting the key identifier.
    if (got4 || got6) guarded_request <= guard_now;
    else if (guard_now) guarded_request <= 1;
    if (reply_meta_valid && reply_meta_ready) begin
      guard_in_sign <= 0;
      guarded_stall <= 0;
    end
    if (packet && guard_now && !guarded_request) begin
      if (beat == 12 && reply_ready && !out_word) guard_in_sign <= 1;
      if (!reply_ready && t3_seen) guarded_stall <= 1;
    end
    if (done && guard_seen) assert (!go);
    if (guard_seen) assert (!(reply_meta_valid && reply_meta_ready));
    if (guard_seen) assert (!save_ctx && !consume);
    if (end_word && guard_seen) assert (reply_data[0]);
    cover (done && guard_now && !guarded_request && !ref_stale && !differs && valid_w && allowed && !go);
    cover (end_word && guard_now && !guarded_request && !ref_stale && !differs && beat == 11);
    cover (end_word && guard_in_sign && !guard_now && !ref_stale && !differs && beat == 16);
    cover (end_word && guarded_stall && !guard_now && !ref_stale && !differs && beat == 11);
`endif
    if (got4 || got6) begin
      assert (!packet);
      ref_epoch <= incoming_epoch;
      spent_at_take <= time_rw[15:0] == 16'h8000;
      same_four <= incoming_epoch == 1 && time_rw[15:0] == 5;
      ref_stale <= time_rw[15] || incoming_epoch != time_rw[15:0];
      ref_unlocked <= unlocked;
    end else begin
      same_four <= same_four && delta_four;
      spent_at_take <= spent_at_take && time_rw[15:0] == 16'h8000;
      ref_stale <= ref_stale || differs;
      ref_unlocked <= ref_unlocked || unlocked;
    end
    if (done && (ref_stale || differs)) assert (!go);
    if (refused_four) refused <= 1;
    if (reply_meta_valid && reply_meta_ready) begin
      assert (!packet && !ref_stale && !differs);
      packet <= 1;
      beat <= 0;
      t3_seen <= 0;
    end
    if (out_word) begin
      assert (packet);
      assert (!reply_data[0] || reply_data[1]);
      beat <= beat + 1;
      if (beat == 10) begin
        t3_seen <= 1;
        reject <= ref_stale || differs;
      end
      if (reply_data[1]) begin
        assert (t3_seen && (beat == 11 || beat == 16));
        assert (reply_data[0] == (reject || guard_seen));
        packet <= 0;
      end
    end
    if (save_ctx || consume)
      assert (!ref_unlocked && !unlocked && !ref_stale && !differs);
    if (save_ctx) assert (end_word && !reply_data[0]);
    cover (end_word && reject && beat == 11 && !guard_seen);
    cover (end_word && reject && beat == 16 && !guard_seen);
    cover (end_word && !reject && differs && !guard_seen);
    cover (save_ctx);
    cover (consume);
    cover (refused_four);
    // Equal tags must fail closed after exhaustion. No alias, even
    // when the lower counter has rolled over several times.
    cover (spent_at_take && done && valid_w && allowed && !go && !guard_seen && ref_epoch == 16'h8000 &&
           time_rw[15:0] == ref_epoch);
    cover (spent_at_take && done && valid_w && allowed && !go && !guard_seen && ref_epoch == 0 &&
           time_rw[15:0] == 16'h8000);
    cover (refused && reply_meta_valid && reply_meta_ready);
  end
end
