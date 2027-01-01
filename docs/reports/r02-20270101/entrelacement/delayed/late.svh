// SPDX-License-Identifier: Apache-2.0
// Track a matching confirmation received at or after any clock change,
// until the first new insertion of the chosen identity. No progress bound.
// The taint follows the actual synchronous read and a copy to the second way.
wire writes_place = record_stamp && stamp_tag[10:0] == place;
wire matching_stamp = tx_cookie == tok && tx_stamp[63:0] != 0;
reg after_step = 0, late = 0, late_q = 0, late_copy = 0;
always @(posedge clk_net) begin
  if (rst_net) begin
    after_step <= 0;
    late <= 0;
    late_q <= 0;
    late_copy <= 0;
  end else begin
    if (clock_step) after_step <= 1;
    if (insert) after_step <= 0;
    if (writes_place) late <= matching_stamp && (after_step || clock_step);
    late_q <= late;
    if (promote && sel) late_copy <= first_q && late_q;
    if (use_it && old_hit) late_copy <= 0;
  end

  if (seen) assert (saved_f);
  if (seen && after_step) assert (barred_f);
  if (late) begin
    assert (after_step && clean && confirm != 0);
    assert (!insert);
  end
  if (late_q && first_q) assert (barred_f);
  if (late_copy) assert (barred_f);
  if (use_it && main_hit) assert (!late_q);
  if (use_it && old_hit) assert (!late_copy);
end
