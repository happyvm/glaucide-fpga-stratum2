// SPDX-License-Identifier: Apache-2.0
// Observe accepted headers, not internal starts. Sum every concurrent grant.
reg [7:0] debt = 0;
reg [13:0] waiting = 0;
reg [8:0] serving = 0;
reg [14:0] mask_age = 0;
reg [7:0] budget4 = 0, budget6 = 0;
reg [7:0] first_delay = 0, elapsed = 0;
reg sending = 0, ipv6 = 0, auth = 0;
wire [7:0] now4 = poll4 > budget4 ? poll4 : budget4;
wire [7:0] now6 = poll6 > budget6 ? poll6 : budget6;
wire accept = meta_valid && meta_ready;
wire eligible = !sending && meta_valid && (meta_data[352] ? req6_ready : req4_ready);
wire [2:0] competing = {2'd0, |poll4} + {2'd0, |poll6}
                     + {2'd0, control4} + {2'd0, control6} + {2'd0, arp};
wire [8:0] next_debt = {1'b0,debt} + competing + req4_valid + req6_valid - finished;
wire word_sent = reply_valid && reply_ready;

always @(posedge clk_net) begin
  // The split top ties this port high. The other three assumptions are
  // contracts of the surrounding arbiters and packet pipeline.
  assume (track);
  if (rst_net) begin
    debt <= 0;
    waiting <= 0;
    serving <= 0;
    mask_age <= 0;
    budget4 <= 0;
    budget6 <= 0;
    first_delay <= 0;
    elapsed <= 0;
    sending <= 0;
    ipv6 <= 0;
    auth <= 0;
  end else begin
    assume (!reserve || competing == 0);
    assume (!finished || debt != 0);
    assume (next_debt <= 127);
    debt <= next_debt;
    assert (debt == {1'b0,pending});
    assert (meta_ready == (eligible && !debt && !competing));
    assert (!accept || (debt == 0 && !competing));
    assert (req4_valid == (accept && !meta_data[352]));
    assert (req6_valid == (accept && meta_data[352]));
    if (req4_valid) assert (req4_data == {meta_data[95:48],meta_data[255:224],meta_data[47:0]});
    if (req6_valid) assert (req6_data == {meta_data[95:48],meta_data[351:96],meta_data[47:0]});

    // Count up elapsed cycles. Neither phase may be rearmed while active.
    assert (!(waiting != 0 && serving != 0));
    assert (serving <= 352);
    assert (!serving || debt == 1);
    assert (hold == (serving == 0 ? 9'd0 : 9'd353 - serving));
    assert (drain == (waiting == 0 ? 14'd0 : 15'd16384 - waiting));
    assert (reserve == (waiting != 0 || serving != 0));
    assert (!waiting || !eligible || debt != 0 || accept);
    if (!eligible || accept || serving || waiting == 16383) waiting <= 0;
    else waiting <= waiting + 1'b1;
    if (accept) serving <= 1;
    else if (finished || serving == 352) serving <= 0;
    else if (serving != 0) serving <= serving + 1'b1;
    // Age includes the current masked edge only when updated.
    assert (mask_age <= 16735);
    if (waiting != 0) assert (mask_age == waiting - 1'b1);
    if (serving != 0) assert (mask_age <= 15'd16382 + serving);
    assert (mask_age != 16735 || !reserve);
    mask_age <= reserve ? mask_age + 1'b1 : 0;

    // Original family, body ownership and residual poll countdown checks.
    budget4 <= now4 == 0 ? 0 : now4 - 1'b1;
    budget6 <= now6 == 0 ? 0 : now6 - 1'b1;
    assert (poll_wait == (budget4 > budget6 ? budget4 : budget6));
    assert (elapsed <= first_delay);
    assert (delay == first_delay - elapsed);
    assert (sending || elapsed == first_delay);
    assert (sending == st && ipv6 == fam && authenticated == auth);
    assert (reply_ready == (sending && reply_valid && elapsed == first_delay &&
            (ipv6 ? pay6_ready : pay4_ready)));
    assert (pay4_valid == (word_sent && !ipv6));
    assert (pay6_valid == (word_sent && ipv6));
    if (pay4_valid) assert (pay4_data == reply_data);
    if (pay6_valid) assert (pay6_data == reply_data);
    if (accept) begin
      sending <= 1;
      ipv6 <= meta_data[352];
      auth <= meta_data[15:0] == 16'd68;
      first_delay <= now4 > now6 ? now4 : now6;
      elapsed <= 0;
    end else if (elapsed < first_delay) elapsed <= elapsed + 1'b1;
    if (word_sent && reply_data[1]) sending <= 0;

    cover (competing == 5 && eligible && !accept);
    cover (debt == 5 && finished && competing == 2);
    cover (eligible && finished && debt == 1 && waiting);
    cover (accept && waiting && budget4 != 0);
    cover (accept && waiting && budget6 != 0);
    cover (serving && finished && eligible);
    cover (mask_age != 0 && !reserve && competing && eligible);
    cover (sending && reply_valid && elapsed < first_delay && pay4_ready && pay6_ready);
  end
end
