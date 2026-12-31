// SPDX-License-Identifier: Apache-2.0
// Observe the internal SFD capture and track one arbitrary slot of the
// 16-entry stamp FIFO via its public handshakes. No restriction on stalls.
reg [15:0] captured = 0, expected = 0;
reg have_sfd = 0;
reg [4:0] put = 0, get = 0;
(* anyconst *) reg [3:0] slot;
wire push = events_valid && events_ready && events_data;
wire pop = stamps_valid && stamps_ready;
always @(posedge clk) begin
  if (rst) begin
    captured <= 0;
    have_sfd <= 0;
    put <= 0;
    get <= 0;
  end else begin
    assert (!events_valid || events_ready);
    assert (latest[79:64] == captured);
    if (events_valid && events_ready && !events_data) begin
      captured <= time_rw[15:0];
      have_sfd <= 1;
    end
    if (push) begin
      // Source contract: no commit without SFD, no overflow.
      assume (have_sfd);
      assume ((put - get) < 5'd16);
      if (put[3:0] == slot) expected <= captured;
      put <= put + 1;
      have_sfd <= 0;
    end
    if (pop) begin
      assert (put != get);
      if (get[3:0] == slot) begin
        assert (stamps_data[79:64] == expected);
        cover (expected == 1 && time_rw[15:0] == 5);
        cover (expected == 16'h7fff && time_rw[15:0] == 16'h8000);
        cover (push);
      end
      get <= get + 1;
    end
  end
end
