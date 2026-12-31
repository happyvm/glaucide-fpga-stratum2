// SPDX-License-Identifier: Apache-2.0
// Independent scoreboard inside a local proof copy of the generated server.
// Reconstruct staleness from handshakes and time inputs. The decision check
// additionally observes done/go, independently of the output and cache checks.
reg [1:0] ref_epoch = 0;
reg ref_stale = 0, ref_unlocked = 0;
reg same_pair = 0, refused = 0;
reg packet = 0, t3_seen = 0, reject = 0;
reg [4:0] beat = 0;
wire got4 = meta4_valid && meta4_ready;
wire got6 = meta6_valid && meta6_ready;
wire [1:0] incoming_epoch = got4 ? meta4_data[1:0] : meta6_data[1:0];
wire out_word = reply_valid && reply_ready;
wire end_word = out_word && reply_data[1];
wire differs = ref_epoch != time_rw[1:0];
wire delta_two = (ref_epoch ^ time_rw[1:0]) == 2'b10;
// The ordinary request would be allowed, except for a mismatch by two
// already present at metadata transfer and unchanged through the decision.
wire refused_pair = done && same_pair && delta_two && valid_w && allowed && !go;
wire unlocked = !synced || stratum[5:0] == 0 || stratum[5:0] >= 16;
always @(posedge clk_net) begin
  if (rst_net) begin
    ref_epoch <= 0;
    same_pair <= 0;
    refused <= 0;
    ref_stale <= 0;
    ref_unlocked <= 0;
    packet <= 0;
    t3_seen <= 0;
    reject <= 0;
    beat <= 0;
  end else begin
    if (got4 || got6) begin
      assert (!packet);
      ref_epoch <= incoming_epoch;
      same_pair <= (incoming_epoch ^ time_rw[1:0]) == 2'b10;
      ref_stale <= incoming_epoch != time_rw[1:0];
      ref_unlocked <= unlocked;
    end else begin
      same_pair <= same_pair && delta_two;
      ref_stale <= ref_stale || differs;
      ref_unlocked <= ref_unlocked || unlocked;
    end
    if (done && (ref_stale || differs)) assert (!go);
    if (refused_pair) refused <= 1;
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
        assert (reply_data[0] == reject);
        packet <= 0;
      end
    end
    if (save_ctx || consume)
      assert (!ref_unlocked && !unlocked && !ref_stale && !differs);
    if (save_ctx) assert (end_word && !reply_data[0]);
    cover (end_word && reject && beat == 11);
    cover (end_word && reject && beat == 16);
    cover (end_word && !reject && differs);
    cover (save_ctx);
    cover (consume);
    cover (refused_pair);
    cover (refused && reply_meta_valid && reply_meta_ready);
  end
end
