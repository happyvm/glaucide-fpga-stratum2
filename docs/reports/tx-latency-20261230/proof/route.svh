// SPDX-License-Identifier: Apache-2.0
// Track each client independently. A poll of N cycles at edge t has
// N-1 cycles left at t+1. Sample the full amount for a simultaneous reply.
reg [7:0] f4 = 0, f6 = 0;
wire [7:0] f4_now = f4 > poll4 ? f4 : poll4;
wire [7:0] f6_now = f6 > poll6 ? f6 : poll6;
wire [7:0] f_max = f4_now > f6_now ? f4_now : f6_now;
wire [7:0] f_prior = f4 > f6 ? f4 : f6;
reg f_production = 1;
reg [8:0] f_age = 0, f_budget = 0;
reg [7:0] f_initial = 0, f_elapsed = 0;
reg f_pay = 0, f_ip6 = 0, f_signed = 0;
wire f_accept = meta_valid && meta_ready;
wire f_cmac = meta_data[15:0] == 16'd68;
wire f_open = f_accept && f_age == 0;
wire f_word = reply_valid && reply_ready;

always @(posedge clk_net) begin
  if (rst_net) begin
    f4 <= 0;
    f6 <= 0;
    f_production <= 1;
    f_age <= 0;
    f_budget <= 0;
    f_initial <= 0;
    f_elapsed <= 0;
    f_pay <= 0;
    f_ip6 <= 0;
    f_signed <= 0;
  end else begin
    f4 <= f4_now == 0 ? 0 : f4_now - 1'b1;
    f6 <= f6_now == 0 ? 0 : f6_now - 1'b1;
    f_production <= f_production && poll4 <= 192 && poll6 <= 192;
    assert (poll_wait == f_prior);
    assert (f_age <= f_budget && f_budget <= 415);
    assert (hold == (f_age == 0 ? 9'd0 : f_budget + 9'd1 - f_age));
    assert (reserve == (f_age != 0));
    // No assumption on poll inputs. This implication specializes the proof
    // to the values guaranteed independently for both generated UDP arbiters.
    assert (!f_production || (f_prior <= 192 && f_budget <= 352 && hold <= 352));
    assert (f_elapsed <= f_initial);
    assert (delay == f_initial - f_elapsed);
    assert (f_pay || f_elapsed == f_initial);
    assert (f_pay == st);
    assert (f_ip6 == fam);
    assert (authenticated == f_signed);
    assert (meta_ready == (!f_pay && meta_valid &&
             (meta_data[352] ? req6_ready : req4_ready)));
    assert (req4_valid == (f_accept && !meta_data[352]));
    assert (req6_valid == (f_accept && meta_data[352]));
    if (req4_valid)
      assert (req4_data == {meta_data[95:48],meta_data[255:224],meta_data[47:0]});
    if (req6_valid)
      assert (req6_data == {meta_data[95:48],meta_data[351:96],meta_data[47:0]});
    assert (reply_ready == (f_pay && reply_valid && f_elapsed == f_initial &&
             (f_ip6 ? pay6_ready : pay4_ready)));
    assert (pay4_valid == (f_word && !f_ip6));
    assert (pay6_valid == (f_word && f_ip6));
    if (pay4_valid) assert (pay4_data == reply_data);
    if (pay6_valid) assert (pay6_data == reply_data);

    if (f_accept) begin
      f_pay <= 1;
      f_ip6 <= meta_data[352];
      f_signed <= f_cmac;
      f_initial <= f_max;
      f_elapsed <= 0;
    end else if (f_elapsed < f_initial) begin
      f_elapsed <= f_elapsed + 1'b1;
    end
    if (f_word && reply_data[1]) f_pay <= 0;
    if (f_open) begin
      f_age <= 1;
      f_budget <= {1'b0,f_max} + (f_cmac ? 9'd160 : 9'd24);
    end else if (f_age != 0) begin
      f_age <= f_age == f_budget ? 0 : f_age + 1'b1;
    end

    cover (f_open && !f_cmac && meta_data[15:0] == 48 && f_max == 0);
    cover (f_open && f_cmac && poll4 == 192 && poll6 == 0);
    cover (f_open && f_cmac && poll4 == 0 && poll6 == 192);
    cover (f_open && poll6 == 64 && f_prior == 191 && poll4 == 0);
    cover (f_pay && f_initial == 255 && hold == 415 && !reply_ready);
    cover (f_accept && reserve && f_cmac);
    cover (f_pay && reply_valid && f_elapsed < f_initial && pay4_ready && pay6_ready);
  end
end
