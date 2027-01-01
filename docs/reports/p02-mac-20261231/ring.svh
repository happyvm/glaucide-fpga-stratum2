// SPDX-License-Identifier: Apache-2.0
// Observe any one location across arbitrary reuses of the physical ring.
(* anyconst *) reg [5:0] slot;
reg [6:0] put = 0, get = 0, ring_count = 0;
reg [75:0] value = 0;
reg readable = 0, owed = 0;
reg [139:0] transfer = 0;
wire push = frames_valid && frames_data[1] && !frames_data[0] && !full && ring_count < 64;
wire pop = ok_e || bad_e;
wire [5:0] distance = slot - get[5:0];
reg held = 0;
always @* begin
  // The result for the oldest frame arrives after prefetch. A second
  // completion cannot arrive before the first stamp has been consumed.
  if (!rst) begin
    assume (!(ok_e && bad_e));
    assume (!pop || (readable && !owed));
  end
  assert (cookie_wr == put && cookie_rd == get);
  assert (ring_count == put-get && ring_count <= 64);
  assert (cookie_full == (ring_count == 64));
  assert (commit == push);
  assert (rewind == (frames_valid && frames_data[1] && frames_data[0]));
  assert (!readable || ring_count != 0);
  assert (pend == owed);
  assert (stamps_valid == (owed && stamps_ready));
  if (distance < ring_count) assert (cookies[slot] == value);
  if (readable && get[5:0] == slot) assert (cookie_head == value);
  if (owed) assert (stamps_data == transfer);
  if (!rst) begin
    cover (push && ok_e && slot == get[5:0]);
    cover (rewind && bad_e);
    cover (held && stamps_valid && |stamps_data[139:64]);
  end
  cover (rst && owed && ring_count != 0);
end
always @(posedge clk) begin
  if (rst) begin
    put <= 0;
    get <= 0;
    ring_count <= 0;
    readable <= 0;
    owed <= 0;
    held <= 0;
  end else begin
    if (push) begin
      if (slot == put[5:0]) value <= cookie_data;
      put <= put+1;
    end
    if (pop) get <= get+1;
    ring_count <= ring_count + push - pop;
    readable <= !pop && ring_count != 0;
    owed <= ok_e || (owed && !stamps_ready);
    if (ok_e) transfer <= {cookie_head, capv};
    held <= owed && !stamps_ready;
  end
end
endmodule
