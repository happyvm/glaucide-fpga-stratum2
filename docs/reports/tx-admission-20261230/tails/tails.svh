// SPDX-License-Identifier: Apache-2.0
// All inputs, including FCS readiness, are free. Watch accepted transfers.
wire header = eh_tx_valid && eh_tx_ready;
wire payload = ep_tx_valid && ep_tx_ready;
wire head_in = eh_rx_valid && eh_rx_ready;
wire word_in = ep_rx_valid && ep_rx_ready;
wire prefix_out = p_tx_valid && p_tx_ready;
wire limit_in = p_rx_valid && p_rx_ready;
wire limit_out = b_tx_valid && b_tx_ready;
wire fcs_in = b_rx_valid && b_rx_ready;
wire final_in = fcs_in && b_rx_data[1];
wire [2:0] grants = {2'd0, h0_rx_valid && h0_rx_ready} + (h1_rx_valid && h1_rx_ready)
  + (h2_rx_valid && h2_rx_ready) + (h3_rx_valid && h3_rx_ready);
wire [2:0] ends = {2'd0, p0_rx_valid && p0_rx_ready && p0_rx_data[1]}
  + (p1_rx_valid && p1_rx_ready && p1_rx_data[1]) + (p2_rx_valid && p2_rx_ready && p2_rx_data[1])
  + (p3_rx_valid && p3_rx_ready && p3_rx_data[1]);
wire [2:0] lanes = {2'd0,ep_rx_data[2]} + ep_rx_data[3] + ep_rx_data[4] + ep_rx_data[5];
wire has_prefix = pre_st != 0;
wire prefix_started = pre_st >= 2 || (pre_st == 1 && pre_count != 0);
wire bound_started = cap_count != 0 || cap_drain;
wire [2:0] h_size = {2'd0, eh_rx_valid} + eh_tail_v;
wire [2:0] e_size = {2'd0, ep_rx_valid} + ep_tail_v;
wire [2:0] p_size = {2'd0, p_rx_valid} + p_tail_v;
wire [2:0] b_size = {2'd0, b_rx_valid} + b_tail_v;
wire [2:0] ep_last = {2'd0, ep_rx_valid && ep_rx_data[1]} + (ep_tail_v && ep_tail[1]);
wire [2:0] p_last = {2'd0, p_rx_valid && p_rx_data[1]} + (p_tail_v && p_tail[1]);
wire [2:0] b_last = {2'd0, b_rx_valid && b_rx_data[1]} + (b_tail_v && b_tail[1]);
wire [16:0] nbytes = {16'd0,p_rx_data[2]} + p_rx_data[3] + p_rx_data[4] + p_rx_data[5];
wire over_limit = ({1'b0, cap_count} + nbytes > 17'd1514);
function legal;
  input [5:0] word;
  begin
    legal = (word[5:2] == 8 || word[5:2] == 12 || word[5:2] == 14 || word[5:2] == 15)
      && (word[1] || (word[5:2] == 15 && !word[0]));
  end
endfunction

// Distance since the preceding prefix last, saturated after its three
// mandatory header words. Advance across the two pending p slots.
function [1:0] distance;
  input [1:0] before_word;
  input valid;
  input last;
  begin
    distance = !valid ? before_word : last ? 0 : before_word == 3 ? 3 : before_word + 1;
  end
endfunction
wire [1:0] d0 = cap_drain || cap_count >= 12 ? 2'd3 : cap_count[3:2];
wire [1:0] d1 = distance(d0,p_rx_valid,p_rx_data[1]);
wire [1:0] d2 = distance(d1,p_tail_v,p_tail[1]);

// Weight the maximum remaining local work of each queued token. Each
// transfer into the next stage consumes at least one unit of this rank.
wire [6:0] pre_rank = (pre_st == 0 ? 7'd0 : pre_st == 1 ? 7'd12-3*pre_count : 7'd3);
wire [6:0] rank = 13*h_size + pre_rank + 3*e_size + 2*p_size + b_size;
wire moved = head_in || prefix_out || limit_in || fcs_in;
reg [3:0] debt = 0;
reg [7:0] rank_max = 0;
reg [15:0] reference = 0;
reg discard = 0;
reg tail_err = 0;
reg delayed = 0;
reg saw_err = 0;
reg startup = 1;
reg tail_due = 0;
always @(posedge clk_net) begin
  if (rst_net) begin
    debt <= 0;
    rank_max <= 0;
    reference <= 0;
    discard <= 0;
    tail_err <= 0;
    delayed <= 0;
    saw_err <= 0;
    startup <= 1;
    tail_due <= 0;
  end else begin
    if (startup) assert (rank == 0 && !debt && !cap_drain);
    startup <= 0;
    assert (grants == header);
    assert (ends == (payload && ep_tx_data[1]));
    assert (head_in == (pre_st == 0 && eh_rx_valid));
    assert (word_in == (pre_st == 2 && ep_rx_valid && p_tx_ready));
    assert ((pre_st == 3) == tail_due);
    if (word_in && ep_rx_data[1] && lanes > 2) tail_due <= 1;
    if (tail_due && p_tx_ready) tail_due <= 0;
    assert ((prefix_out && p_tx_data[1]) ==
            ((tail_due && p_tx_ready) || (word_in && ep_rx_data[1] && lanes <= 2)));
    // Internal data shape and connectivity, even for malformed payloads.
    assert (!eh_tail_v || eh_rx_valid);
    assert (!ep_tail_v || ep_rx_valid);
    assert (!p_tail_v || p_rx_valid);
    assert (!b_tail_v || b_rx_valid);
    assert (!eh_tx_valid || eh_tx_ready);
    assert (!ep_tx_valid || ep_tx_ready);
    assert (!p_tx_valid || p_tx_ready);
    assert (!b_tx_valid || b_tx_ready);
    assert (!ep_rx_valid || arb_st || (ep_tail_v ? ep_tail[1] : ep_rx_data[1]));
    assert (pre_st != 1 || pre_count <= 2);
    assert (pre_st != 3 || ((pre_n == 1 || pre_n == 2) && pre_error == tail_err));
    assert (cap_count == reference && cap_drain == discard);
    assert (cap_count[1:0] == 0);
    if (limit_in) begin
      if (p_rx_data[1]) begin
        reference <= 0;
        discard <= 0;
      end else if (discard || reference == 1512) begin
        reference <= 0;
        discard <= 1;
      end else reference <= reference + 4;
    end
    assert (cap_count <= 1514 && (!cap_drain || cap_count == 0));
    assert (prefix_started == (p_rx_valid ? !(p_tail_v ? p_tail[1] : p_rx_data[1]) : bound_started));
    if (prefix_out) assert (legal(p_tx_data[5:0]));
    if (p_rx_valid) assert (legal(p_rx_data[5:0]));
    if (p_tail_v) assert (legal(p_tail[5:0]));
    if (limit_out) assert (legal(b_tx_data[5:0]));
    if (b_tail_v) assert (legal(b_tail[5:0]));
    if (b_rx_valid) assert (legal(b_rx_data[5:0]));

    // Payload abort is forwarded straight away or in the deferred tail.
    if (word_in && ep_rx_data[1]) begin
      tail_err <= ep_rx_data[0];
      assert (prefix_out);
      if (p_tx_data[1]) assert (p_tx_data[0] == ep_rx_data[0]);
    end
    if (pre_st == 3 && p_tx_ready)
      assert (prefix_out && p_tx_data[1] && p_tx_data[0] == tail_err);
    assert (limit_in == (p_rx_valid && (cap_drain || b_tx_ready)));
    assert (limit_out == (limit_in && !cap_drain));
    if (limit_out) begin
      assert (over_limit == (reference == 1512 && p_rx_data[3]));
      assert (b_tx_data[1:0] == (over_limit ? 2'b11 : p_rx_data[1:0]));
    end

    // H - payload_last, including a temporarily open arbitration grant.
    assert (arb_st + ep_last == h_size + (pre_st == 1 || pre_st == 2));
    // H - FCS_input_last. A length abort advances one end ahead of its
    // original payload last, which the limiter silently consumes later.
    assert ({1'b0,debt} + cap_drain == h_size + has_prefix + p_last + b_last);
    if (final_in) assert (debt != 0);
    assert (d2 == (pre_st == 0 ? 0 : pre_st == 1 ? pre_count : 3));
    if (p_rx_valid && p_rx_data[1]) assert (d0 == 3);
    if (p_tail_v && p_tail[1]) assert (d1 == 3);
    if (b_rx_valid && b_rx_data[1]) begin
      assert (cap_count == (b_tail_v ? 4 : 0));
      if (b_tail_v) assert (!b_tail[1]);
    end
    if (b_tail_v && b_tail[1]) assert (cap_count == 0);
    assert (debt <= 4);
    debt <= debt + header - final_in;

    assert (rank <= 50 && rank <= rank_max);
    if (!rank) assert (!debt && !cap_drain && !arb_st && !bound_started);
    if (rank && (!b_rx_valid || b_rx_ready) && (!arb_st || !ep_tx_ready || arb_pv))
      assert (moved || payload);
    assert (payload == (arb_st && arb_pv && ep_tx_ready));
    assert (!arb_st || !header);
    if (rank && !arb_st && b_rx_ready) assert (moved);
    assert (!moved || rank != 0);
    rank_max <= rank + 13*header + 3*payload - moved;

    delayed <= b_rx_valid && !b_rx_ready && b_rx_data[1];
    if (final_in && b_rx_data[0]) saw_err <= 1;
    cover (delayed && final_in && !b_rx_data[0]);
    cover (delayed && final_in && b_rx_data[0]);
    cover (pre_st == 3 && prefix_out && p_tx_data[0]);
    cover (word_in && prefix_out && p_tx_data[1:0] == 3);
    cover (saw_err && final_in && !b_rx_data[0]);
    cover (header && final_in);
    cover (debt >= 3 && eh_tail_v && ep_tail_v);
    cover (debt == 4);
  end
end
