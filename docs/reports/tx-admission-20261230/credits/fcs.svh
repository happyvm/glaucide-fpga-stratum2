// SPDX-License-Identifier: Apache-2.0
// Reconstruct the expected body size from accepted input beats. The countdown
// starts only after a good last, and advances only on available output slots.
reg [15:0] f_before = 0, f_expected = 0;
reg [4:0] f_left = 0;
reg f_blocked = 0, f_was_busy = 0;
wire f_take = inp_valid && inp_ready;
wire f_end = f_take && inp_data[1];
wire f_abort = f_end && inp_data[0];
wire f_done = out_valid && out_ready && out_data[1];
wire f_busy = f_left != 0;
wire [15:0] f_total = f_before + (inp_data[2] ? 16'd4 : inp_data[3] ? 16'd3 :
                                 inp_data[4] ? 16'd2 : 16'd1);
wire [15:0] f_rounded = f_before + 16'd4;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_before <= 0;
    f_expected <= 0;
    f_left <= 0;
    f_blocked <= 0;
    f_was_busy <= 0;
  end else begin
    assert (st <= 4 && f_busy == (st != 0));
    assert (f_before[1:0] == 0);
    if (!f_busy) assert (count == f_before);
    if (f_busy) assert (!error && f_before == 0 && f_left <= 16 && n >= 1 && n <= 4);
    if (st == 1) begin
      assert (count < 60 && count[1:0] == 0 && f_expected == 60);
      assert (f_left == 16 - count[5:2]);
    end
    if (st >= 2) begin
      assert (count == f_expected && count >= 60);
      assert (f_left == (st == 2 ? 2 : 1));
    end
    assert (inp_ready == (inp_valid && !f_busy && out_ready));
    if (f_busy) assert (out_valid == out_ready);
    assert (finished == f_done);
    assert (finished == (f_abort || (out_ready && f_left == 1)));
    assert ((f_done && out_data[0]) == f_abort);
    assert ((body_len != 0) == (f_done && !out_data[0]));
    if (body_len != 0) assert (body_len == f_expected);

    if (f_take) f_before <= inp_data[1] ? 0 : f_total;
    if (f_end && !f_abort) begin
      f_expected <= f_total < 60 ? 16'd60 : f_total;
      // Short frames emit their last data during acceptance. Count the
      // outstanding zero words and aligned FCS. Otherwise two slots remain.
      f_left <= f_total < 60 ? 5'd16 - f_rounded[5:2] : 5'd2;
    end
    if (f_busy && out_ready) f_left <= f_left - 1;
    f_blocked <= !out_ready && f_left == 1;
    f_was_busy <= f_busy;
    cover (f_blocked && finished && body_len == 60);
    cover (f_blocked && finished && body_len == 61);
    cover (f_abort && finished && f_before == 60);
    cover (f_abort && finished && f_was_busy);
  end
end

// Limit the cover search only. The proof above has unconstrained stalls.
`ifdef WITNESS
(* anyconst *) reg [1:0] example;
reg [4:0] step = 0;
wire s_short = example == 0;
wire s_partial = example == 1;
wire s_last = s_short || step == 15;
wire s_err = (s_short && step != 0) || (example == 3 && step == 15);
always @(posedge clk_net) begin
  step <= step + 1;
  assume (!rst_net && inp_valid && inp_data[37:6] == 0);
  assume (inp_data[5:2] == (s_partial && step == 15 ? 4'h8 : 4'hf));
  assume (inp_data[1:0] == {s_last,s_err});
  assume (out_ready == !((s_short && step == 15) || (s_partial && step == 17)));
end
`endif
