// SPDX-License-Identifier: Apache-2.0
// Observe the nibbles on the actual pins, independently of cnt and state.
// f_prefix counts the preceding high tx_en samples, saturating at 16.
// The assertion at E+1 sees the values loaded by the nonblocking updates
// at E. The reset relevant to the launch is the one sampled at E.
reg [4:0] f_prefix = 0;
reg f_pending = 0, f_reset = 0, f_cancel = 0, f_fired = 0;
reg f_prev_pre = 0, f_prev_mark = 0, f_recovered = 0, f_prior = 0;
wire f_launch = !rst_tx && (F_EARLY ? sfd : pre_sfd);
wire f_d_on_wire = tx_en && f_prefix == 15 && txd == 4'hd;
wire f_payload = tx_en && f_prefix == 16;
always @(posedge clk_tx) begin
  // Use only the pins to identify the final low nibble before the SFD.
  assert (pre_sfd == (tx_en && f_prefix == 14));
  assert (sfd == (F_EARLY ? pre_sfd : o_sfd));
  assert (!tx_en || f_prefix >= 15 || txd == 4'h5);
  assert (!f_launch || (tx_en && txd == 4'h5 && !o_sfd));

  // Equivalence in both directions. A D in the body is not an SFD.
  assert (o_sfd == f_pending);
  assert (f_d_on_wire == f_pending);
  assert (o_sfd == (tx_en && f_prefix == 15));
  assert (!o_sfd || (tx_en && txd == 4'hd && !pre_sfd));
  assert (!f_payload || (!o_sfd && !pre_sfd && !sfd && f_fired));
  assert (!f_prev_pre || !pre_sfd);
  assert (!f_prev_mark || !o_sfd);
  assert (!f_fired || !f_launch);
  if (!tx_en && f_prefix != 0) assert (f_fired);
  if (f_reset) assert (!tx_en && txd == 0 && !sfd && !o_sfd && !underrun);
  if (f_cancel) assert (f_reset && !f_pending && !f_fired);

  f_pending <= f_launch;
  f_reset <= rst_tx;
  f_cancel <= rst_tx && pre_sfd;
  f_prev_pre <= pre_sfd;
  f_prev_mark <= o_sfd;
  if (rst_tx || !tx_en) begin
    f_prefix <= 0;
    f_fired <= 0;
  end else begin
    if (f_prefix < 16) f_prefix <= f_prefix + 1'b1;
    if (f_launch) f_fired <= 1;
  end
  if (f_cancel) f_recovered <= 1;
  if (rst_tx) f_prior <= 0;
  else if (o_sfd) f_prior <= 1;

  cover (f_pending && f_d_on_wire && !rst_tx);
  cover (f_prev_mark && f_payload && txd == 4'hd && !o_sfd && !sfd);
  cover (f_cancel && !tx_en && !o_sfd);
  cover (f_recovered && o_sfd);
  cover (f_prior && o_sfd);
  cover (f_pending && rst_tx && o_sfd);
  cover (underrun && f_fired);
end
