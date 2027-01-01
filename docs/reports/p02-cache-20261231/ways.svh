// SPDX-License-Identifier: Apache-2.0
// Track a fixed but arbitrary address of both ways, including warm reset.
// The memory model samples the old contents on concurrent read/write.
(* anyconst *) reg [10:0] addr_f;
wire [65:0] primary_f = xl_ctx[addr_f], secondary_f = xl_old_ctx[addr_f];
wire [127:0] peer_f = xl_peer[addr_f], older_peer_f = xl_old_peer[addr_f];
wire [127:0] stamps_f = xl_stamps[addr_f];
wire [63:0] older_tx_f = xl_old_tx[addr_f];
wire selected_f = xl_lookup_slot == addr_f;
wire erase_f = xl_initializing && xl_init[10:0] == addr_f;
wire save_f = save_ctx && selected_f;
wire move_f = promote && selected_f;
wire invalidate_f = consume && main_hit && selected_f;
wire retire_f = consume && old_hit && selected_f;
wire confirm_f = record_stamp && stamp_tag[10:0] == addr_f;
reg past_f = 0, sampled_f = 0;
reg [65:0] main_next_f, old_next_f;
reg [127:0] peer_next_f, old_peer_next_f, stamps_next_f;
reg [63:0] old_tx_next_f;
reg [65:0] main_read_f, old_read_f;
reg [127:0] peer_read_f, old_peer_read_f, stamps_read_f;
reg [63:0] old_tx_read_f;
always @(posedge clk_net) begin
  // Capture an independent post-write image. A reset clears control only.
  past_f <= 1;
  sampled_f <= !rst_net && selected_f;
  main_read_f <= primary_f;
  old_read_f <= secondary_f;
  peer_read_f <= peer_f;
  old_peer_read_f <= older_peer_f;
  stamps_read_f <= stamps_f;
  old_tx_read_f <= older_tx_f;
  main_next_f <= rst_net || !(erase_f || save_f || invalidate_f)
                 ? primary_f : {save_f,sel6,m_rxts};
  old_next_f <= rst_net || !(erase_f || move_f || retire_f)
                ? secondary_f : {move_f,xl_ctx_q[64:0]};
  peer_next_f <= !rst_net && save_f ? m_src : peer_f;
  old_peer_next_f <= !rst_net && move_f ? xl_peer_q : older_peer_f;
  old_tx_next_f <= !rst_net && move_f ? xl_stamps_q[63:0] : older_tx_f;
  stamps_next_f <= rst_net ? stamps_f : erase_f ? {tx_stamp[127:64],64'd0}
                   : confirm_f ? tx_stamp : stamps_f;
  assert (xl_init <= 2048);
  assert (!xl_rows_ready || xl_init == 2048);
  if (past_f) begin
    assert (primary_f == main_next_f);
    assert (secondary_f == old_next_f);
    assert (peer_f == peer_next_f);
    assert (older_peer_f == old_peer_next_f);
    assert (stamps_f == stamps_next_f);
    assert (older_tx_f == old_tx_next_f);
  end
  if (sampled_f) begin
    assert (xl_ctx_q == main_read_f);
    assert (xl_old_ctx_q == old_read_f);
    assert (xl_peer_q == peer_read_f);
    assert (xl_old_peer_q == old_peer_read_f);
    assert (xl_stamps_q == stamps_read_f);
    assert (xl_old_tx_q == old_tx_read_f);
  end
  if (xl_init > {1'b0,addr_f} && secondary_f[65]) assert (older_tx_f != 0);
  if (sampled_f && xl_rows_ready && xl_old_ctx_q[65]) assert (xl_old_tx_q != 0);
  if (promote) begin
    assert (save_ctx && xl_rows_ready && xl_ctx_q[65]);
    assert (xl_stamps_q[127:64] == xl_ctx_q[63:0] && xl_stamps_q[63:0] != 0);
  end
  if (done && valid_w && selected_f) begin
    assert (sampled_f);
    // Compare the two actual hit signals to the sampled RAM data, including
    // family, peer and cookie. Only the main way needs a live confirmation.
    assert (main_hit == (xl_rows_ready && main_read_f == {1'b1,sel6,xl_lookup} &&
            peer_read_f == m_src && stamps_read_f[127:64] == xl_lookup &&
            stamps_read_f[63:0] != 0));
    assert (old_hit == (xl_rows_ready && old_read_f == {1'b1,sel6,xl_lookup} &&
            old_peer_read_f == m_src));
    if (main_hit) assert (previous_tx == stamps_read_f[63:0]);
    if (old_hit && !main_hit) assert (previous_tx == old_tx_read_f);
  end
  if (done && valid_w && selected_f && old_hit) assert (xl_old_tx_q != 0);
end
