// SPDX-License-Identifier: Apache-2.0
// Strengthen the existing RATE check at the state boundaries that own cs.
wire [3:0] selected_peer = 4'b0001 << cs;
wire rate_use = send_l4 || send_l6 || send_q4 || send_q6;
always @(posedge clk_net) begin
  assert ((server_slots_w & (server_slots_w - 4'd1)) == 0);
  assert ((server_slots & (server_slots - 4'd1)) == 0);
  if (take_m && m_hit) assert (server_slots_w == (4'b0001 << m_idx));
  if ((is_rx && hit) || is_verify || is_verify_done || is_chk)
    assert (server_slots == selected_peer);
  if (is_miss && (kr || kd)) assert (server_slots == selected_peer);
  if (is_lkp || is_lwt || is_req) assert (!kr && !kd);
  if (w_rate) assert (server_slots == selected_peer && shared_set == 0);
  assert ({rate_set3,rate_set2,rate_set1,rate_set0} == 0);
  assert (group_w == 0);
  assert (!send_l6 && !send_q6);
  if (rate_use && group_w != 0)
    assert (group_elapsed >= ticks && (awaiting_tx & group_w) == 0);
  if (changed && s_en) assert (!rate_use);
end

// A lookup is chosen at scan, then issued, then matched before UDP request.
// If an epoch changes while waiting for the lookup response, consume the
// response but never let that old transaction reach the request port.
wire selected_lookup = do_sc && sc_next == 6;
reg ticket = 0, resolved = 0;
reg [1:0] chosen_slot = 0;
reg [15:0] chosen_epoch = 0;
always @(posedge clk_net) begin
  if (rst_net) begin
    ticket <= 0;
    resolved <= 0;
  end else begin
    if (selected_lookup) begin
      ticket <= 1;
      chosen_slot <= ix;
      chosen_epoch <= epoch;
    end
    if (changed || cancel_poll || w_dead || (got && !found) || send_q4 || send_q6)
      ticket <= 0;
    resolved <= (got && found) || (resolved && is_req && !cancel_poll && !send_q4 && !send_q6);
  end
  if (is_scan && scan_ready && scan_action[4]) assert (active);
  if (selected_lookup) assert (active && !changed && !rebase_n && sc_lkp);
  if (is_lkp || is_lwt || is_req) begin
    assert (s_en);
    if (!rebase_n) assert (ticket && chosen_slot == cs && chosen_epoch == epoch);
  end
  if (rate_use) assert (ticket && chosen_slot == cs && chosen_epoch == epoch && !changed);
  if (is_req) assert (resolved);
  if (changed && (is_lkp || is_req || lookup_done)) assert (cancel_poll);
end

// A single peer still receives the normal per-slot backoff.
reg rate_write = 0;
reg [1:0] rate_slot = 0;
reg [3:0] rate_exp = 0;
always @(posedge clk_net) begin
  assert (epoch == time_rw[15:0] && poll_log2 == 6);
  assert ({up3_en,up2_en,up1_en,up0_en,up3_v6,up2_v6,up1_v6,up0_v6} == 8'hf0);
  assert ({arp_lookup_valid,nd_lookup_valid,req4_valid,req6_valid} ==
          {send_l4,send_l6,send_q4,send_q6});
  rate_write <= !rst_net && w_rate;
  rate_slot <= cs;
  rate_exp <= kx_s < 6 ? 7 : kx_s < 10 ? kx_s + 1 : 10;
  if (rate_write) begin
    case (rate_slot)
      0: assert (kx0 == rate_exp);
      1: assert (kx1 == rate_exp);
      2: assert (kx2 == rate_exp);
      3: assert (kx3 == rate_exp);
    endcase
  end
end
