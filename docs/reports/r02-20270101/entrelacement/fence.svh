// SPDX-License-Identifier: Apache-2.0
// Unwrap saved times in one arbitrary half-era, including across 2036.
(* anyconst *) reg [63:0] start_f;
(* anyconst *) reg [63:0] chosen_f;
wire [63:0] rank_rx = m_rxts-start_f, rank_last = xl_floor-start_f;
wire [63:0] rank_fence = xl_barrier-start_f, rank_token = chosen_f-start_f;
reg saved_f = 0, barred_f = 0;
wire arm = xl_have_floor && (clock_step || (done && go_n && !monotonic));
always @(posedge clk_net) begin
  if (rst_net) begin
    saved_f <= 0;
    barred_f <= 0;
  end else begin
    if (save_ctx && m_rxts == chosen_f) saved_f <= 1;
    if (saved_f && arm) barred_f <= 1;
  end
  if (save_ctx) begin
    assume (!rank_rx[63]);
    assert (monotonic && !arm);
    if (xl_have_floor) assert (rank_rx > rank_last);
  end
  if (xl_have_floor) assert (!rank_last[63]);
  if (xl_barred) begin
    assert (xl_have_floor);
    assert (rank_fence <= rank_last);
  end
  if (saved_f) begin
    assert (xl_have_floor && rank_token <= rank_last);
    if (m_rxts == chosen_f) assert (!monotonic && !save_ctx && !consume);
  end
  if (barred_f) begin
    assert (saved_f && xl_barred && rank_token <= rank_fence);
    if (xl_lookup == chosen_f) assert (!fresh && !consume);
  end
  if (consume) begin
    assert (!clock_step && !stale && clock_ok && go_n && xl_version);
    assert (xl_lookup != 0 && xl_client_rx != org && xl_client_rx != 0);
    assert (origin == xl_client_rx && m_rxts != previous_tx);
    assert (main_hit || old_hit);
  end
  if (done && go && !consume) assert (origin == org);
end
