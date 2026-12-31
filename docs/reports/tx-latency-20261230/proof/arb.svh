// SPDX-License-Identifier: Apache-2.0
// Observe the port of the accepted header until its last word. After
// completion the same port remains the round-robin history. A reservation
// masks input 0 (IP control) or input 1 (UDP client), never both.
reg f_open = 0, f_one = 0;
reg f_stalled = 0, f_masked = 0;
wire f_v0 = r0_valid && (!reserve || F_MASK_ONE);
wire f_v1 = r1_valid && (!reserve || !F_MASK_ONE);
wire f_grant = !f_open && req_ready && (f_v0 || f_v1);
wire f_choose_one = f_v1 && (!f_v0 || !f_one);
wire f_word = f_open && payload_ready && (f_one ? p1_valid : p0_valid);
wire [37:0] f_data = f_one ? p1_data : p0_data;
wire f_protected = F_MASK_ONE ? r1_valid : r0_valid;
wire f_other = F_MASK_ONE ? r0_valid : r1_valid;
wire f_take = F_MASK_ONE ? r1_ready : r0_ready;
wire f_payload = F_MASK_ONE ? p1_valid : p0_valid;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_open <= 0;
    f_one <= 0;
    f_stalled <= 0;
    f_masked <= 0;
  end else begin
    assert (f_open == st);
    assert (!f_open || f_one == gr);
    assert (f_one == rr);
    assert (req_valid == f_grant);
    assert (r0_ready == (f_grant && !f_choose_one));
    assert (r1_ready == (f_grant && f_choose_one));
    assert (!reserve || !f_take);
    if (f_grant) assert (req_data == (f_choose_one ? r1_data : r0_data));
    assert (payload_valid == f_word);
    assert (p0_ready == (f_word && !f_one));
    assert (p1_ready == (f_word && f_one));
    if (f_word) assert (payload_data == f_data);

    if (req_valid && req_ready) begin
      f_open <= 1;
      f_one <= r1_valid && r1_ready;
    end
    if (payload_valid && payload_ready && payload_data[1]) f_open <= 0;

    // A competing request and a reservation cannot steal an open frame.
    f_stalled <= f_open && f_one == F_MASK_ONE && reserve && f_payload && !payload_ready;
    f_masked <= !f_open && f_protected && !f_other && reserve && req_ready;
    cover (f_stalled && reserve && f_other && f_word && f_data[1]);
    cover (f_masked && !reserve && f_take);
    cover (reserve && f_protected && req_valid && !f_take);
    cover (reserve && f_protected && f_word && f_one != F_MASK_ONE && f_data[1]);
  end
end
