// SPDX-License-Identifier: Apache-2.0
// An arbitrary identity remains spent until another insertion of that identity.
// Track provenance independently of both arrays, including a late confirmation.
(* anyconst *) reg [10:0] place;
(* anyconst *) reg [63:0] tok;
(* anyconst *) reg [127:0] host;
(* anyconst *) reg fam;
wire [65:0] a = xl_ctx[place], b = xl_old_ctx[place];
wire [127:0] ack = xl_stamps[place];
wire pa = a == {1'b1,fam,tok} && xl_peer[place] == host;
wire pb = b == {1'b1,fam,tok} && xl_old_peer[place] == host;
wire [63:0] pb_tx = xl_old_tx[place];
wire sel = xl_lookup_slot == place;
wire who = sel && sel6 == fam && m_src == host;
wire insert = save_ctx && who && m_rxts == tok;
wire lookup = done && valid_w && who && xl_lookup == tok;
wire use_it = lookup && xl_reply;
wire clean = xl_init > {1'b0,place};
reg seen = 0, spent = 0, was_sel = 0, read_clean = 0;
reg first = 0, second = 0, first_q = 0, second_q = 0;
reg [63:0] confirm = 0, held = 0, confirm_q = 0, held_q = 0;
reg tracking = 0;
reg [63:0] expected;
wire ack_here = (ack[127:64] == tok) && (ack[63:0] != 0);

always @(posedge clk_net) begin
  if (rst_net) begin
    seen <= 0;
    spent <= 0;
    was_sel <= 0;
    read_clean <= 0;
    first <= 0;
    second <= 0;
    confirm <= 0;
    tracking <= 0;
  end else begin
    if (insert) begin seen <= 1; spent <= 0; end
    if (use_it) spent <= 1;
    if (record_stamp && stamp_tag[10:0] == place)
      confirm <= tx_stamp[127:64] == tok ? tx_stamp[63:0] : 64'd0;
    if (save_ctx && sel) first <= insert;
    if (use_it && main_hit) first <= 0;
    if (promote && sel) begin
      second <= first_q;
      held <= confirm_q;
    end
    if (use_it && old_hit) second <= 0;
    if (done) begin
      tracking <= use_it;
      expected <= main_hit ? confirm_q : held_q;
    end
    was_sel <= sel;
    read_clean <= clean;
    first_q <= first;
    second_q <= second;
    confirm_q <= confirm;
    held_q <= held;
  end
  assert (xl_init <= 2048);
  assert (!xl_rows_ready || xl_init == 2048);
  assert (!spent || seen);
  assert (!seen || clean);
  if (insert) begin
    // fence.svh establishes uniqueness within the half-era.
    assume (!seen);
    assert (!ack_here);
    assert (!(record_stamp && stamp_tag[10:0] == place && tx_stamp[127:64] == tok));
  end
  assert (!first || !second);
  assert (clean || confirm == 0);
  assert ((!first && !second) || (seen && !spent));
  if (clean) begin
    assert (pa == first);
    assert (pb == second);
    assert (!second || (pb_tx == held && held != 0));
    assert (confirm == (ack_here ? ack[63:0] : 64'd0));
  end
  if (was_sel && read_clean) begin
    assert (first_q == (xl_ctx_q == {1'b1,fam,tok} && xl_peer_q == host));
    assert (second_q == (xl_old_ctx_q == {1'b1,fam,tok} && xl_old_peer_q == host));
    assert (!second_q || (held_q == xl_old_tx_q && held_q != 0));
    assert (confirm_q == (xl_stamps_q[127:64] == tok ? xl_stamps_q[63:0] : 64'd0));
  end
  if (lookup && xl_rows_ready) begin
    assert (was_sel && read_clean);
    assert (first_q == first && second_q == second);
    assert (main_hit == (first && confirm_q != 0));
    assert (old_hit == second);
  end
  if (promote && sel) begin
    assert (was_sel && read_clean);
    assert (first_q == first);
    if (first_q) assert (confirm_q != 0);
  end
  if (use_it) begin
    assert (seen && !spent && (first || second));
    assert (xl_rows_ready && previous_tx != 0);
    assert (previous_tx == (main_hit ? confirm_q : held_q));
  end
  if (tracking) begin
    assert (xl_used && !kod && xl_t3 == expected && expected != 0);
    if (send_o && at40) assert (t3 == expected);
  end
end
