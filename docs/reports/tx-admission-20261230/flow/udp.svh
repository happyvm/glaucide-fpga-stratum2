// SPDX-License-Identifier: Apache-2.0
// One obligation before the IP descriptor, then one output payload.
reg f_debt = 0, f_ended = 0, f_body = 0, f_abort = 0;
reg [1:0] f_delay = 0;
reg [7:0] f_used = 0, f_left = 0;
reg [15:0] f_length = 0;
reg [F_IN-1:48] f_peer = 0;
reg f_wait = 0, f_stall = 0;
wire f_take = req_valid && req_ready;
wire f_store = payload_valid && payload_ready;
wire f_header = ip_req_valid && ip_req_ready;
wire f_word = ip_payload_valid && ip_payload_ready;
wire f_last = f_word && ip_payload_data[1];
wire [7:0] f_size = payload_data[2] ? 4 : payload_data[3] ? 3 : payload_data[4] ? 2 : 1;
wire [7:0] f_total = f_used + f_size;
wire [15:0] f_iplen = {8'd0, f_used} + 16'd8;
wire [3:0] f_keep = f_left == 1 ? 4'h8 : f_left == 2 ? 4'hc :
                    f_left == 3 ? 4'he : 4'hf;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_debt <= 0;
    f_ended <= 0;
    f_body <= 0;
    f_used <= 0;
    f_left <= 0;
    f_abort <= 0;
    f_delay <= 0;
    f_length <= 0;
    f_peer <= 0;
    f_wait <= 0;
    f_stall <= 0;
  end else begin
    assert (st <= 6);
    assert (f_debt == (st != 0 && st != 3));
    assert (f_body == (st == 3));
    assert (f_ended == (st == 2 || st >= 4));
    assert (f_delay == (st == 4 ? 3 : st == 5 ? 2 : st == 6 ? 1 : 0));
    assert (req_ready == (req_valid && !f_debt && !f_body));
    assert (payload_ready == (payload_valid && f_debt && !f_ended));
    assert (ip_req_valid == (f_ended && f_delay == 0 && ip_req_ready));
    assert (ip_payload_valid == (f_body && ip_payload_ready));
    if (f_debt || f_body) begin
      assert (n == f_used && len == f_length && abort == f_abort);
      assert (ip_req_data[F_OUT-1 -: F_IN-48] == f_peer);
    end
    if (st == 1) assert (f_used[1:0] == 0);
    if (f_ended || f_body) assert (f_used > 0 && f_used <= 128);
    if (st == 2 || f_body) assert (checksum != 0);
    if (f_header) begin
      assert (f_debt && !f_take);
      assert (ip_req_data[F_SHIFT +: 24] == {8'd17, f_iplen});
    end
    if (f_body) begin
      assert (f_left > 0 && f_left <= 136);
      assert (f_left + {1'b0, oc} == f_iplen);
    end
    if (f_word) begin
      assert (ip_payload_data[1] == (f_left <= 4));
      assert (ip_payload_data[0] == (f_left <= 4 && f_abort));
      assert (ip_payload_data[5:2] == f_keep);
    end

    if (f_take) begin
      f_debt <= 1;
      f_used <= 0;
      f_abort <= 0;
      f_length <= req_data[15:0];
      f_peer <= req_data[F_IN-1:48];
    end
    if (f_store) begin
      if (f_used < 128) f_used <= f_total;
      if (f_used == 128 || (payload_data[1] && (payload_data[0] || f_total != f_length)))
        f_abort <= 1;
      if (payload_data[1]) begin
        f_ended <= 1;
        f_delay <= 3;
      end
    end
    if (f_delay != 0) f_delay <= f_delay - 1;
    if (f_header) begin
      f_debt <= 0;
      f_ended <= 0;
      f_body <= 1;
      f_left <= f_iplen[7:0];
    end
    if (f_word) f_left <= f_last ? 0 : f_left - 4;
    if (f_last) f_body <= 0;
    f_wait <= f_ended && f_delay == 0 && !ip_req_ready;
    f_stall <= f_body && f_left <= 4 && !ip_payload_ready;
    cover (f_wait && f_header && f_abort);
    cover (f_wait && f_header && !f_abort);
    cover (f_stall && f_last && !ip_payload_data[0]);
    cover (f_stall && f_last && ip_payload_data[0]);
  end
end
