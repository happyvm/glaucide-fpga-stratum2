// SPDX-License-Identifier: Apache-2.0
// Separate obligations: finish the emitted frame, and consume the input.
// The first may close earlier on invalid length or clipping.
reg f_open = 0, f_consume = 0;
reg [3:0] f_words = 0;
reg [15:0] f_left = 0;
reg f_wait = 0, f_stall = 0, f_drained = 0;
wire f_take = req_valid && req_ready;
wire f_header = hdr_valid && hdr_ready;
wire f_read = payload_valid && payload_ready;
wire f_word = out_valid && out_ready;
wire f_last = f_word && out_data[1];
wire [15:0] f_size = payload_data[2] ? 4 : payload_data[3] ? 3 :
                     payload_data[4] ? 2 : 1;
wire f_bad = f_left == 0 || f_left > F_MAX;
wire f_prefix = f_words != 0;
wire f_drain = f_consume && !f_open;
wire f_forward = f_open && !f_prefix;
wire f_complete = f_prefix ? (f_words == 1 && f_bad) :
                  (payload_data[1] || f_left <= f_size);
wire f_error = f_prefix || payload_data[0] || !payload_data[1] || f_left != f_size;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_open <= 0;
    f_consume <= 0;
    f_words <= 0;
    f_left <= 0;
    f_wait <= 0;
    f_stall <= 0;
    f_drained <= 0;
  end else begin
    assert (f_open == (st == 1 || st == 2));
    assert (f_consume == (st != 0));
    assert (f_prefix == (st == 1));
    assert (f_words <= F_WORDS);
    if (f_prefix) begin
      assert (cnt == (F_WORDS - f_words) * 4);
      assert (bad == f_bad && n == 0);
      assert (f_shift == (f_image << (cnt * 8)));
    end
    if (f_open) assert ({1'b0, n} + f_left == len);
    if (f_forward) assert (len <= F_MAX && f_left != 0);
    assert (f_take == f_header);
    assert (req_ready == (req_valid && !f_consume && hdr_ready));
    assert (hdr_valid == f_take);
    if (f_header) assert (hdr_data == {req_data[F_IN-1 -: 48], F_TYPE});
    assert (out_valid == (out_ready && (f_prefix || (f_forward && payload_valid))));
    assert (payload_ready == (payload_valid && (f_drain || (f_forward && out_ready))));
    if (f_word) begin
      assert (f_open && !f_header);
      assert (out_data[1] == f_complete);
      assert (out_data[0] == (f_complete && f_error));
      assert (out_data[5:2] == 4'hf || (out_data[1] &&
              (out_data[5:2] == 4'h8 || out_data[5:2] == 4'hc || out_data[5:2] == 4'he)));
    end
    if (f_drain) assert (!f_word && !f_header);

    if (f_take) begin
      f_open <= 1;
      f_consume <= 1;
      f_words <= F_WORDS;
      f_left <= req_data[F_SHIFT +: 16];
    end
    if (f_word && f_prefix) f_words <= f_words - 1;
    if (f_word && f_forward && !f_last) f_left <= f_left - f_size;
    if (f_last) f_open <= 0;
    if (f_read && payload_data[1]) f_consume <= 0;
    f_wait <= req_valid && !f_consume && !hdr_ready;
    f_stall <= f_open && !out_ready;
    f_drained <= f_drain && f_read && payload_data[1];
    cover (f_wait && f_take);
    cover (f_stall && f_last && !out_data[0]);
    cover (f_last && f_prefix && out_data[0]);
    cover (f_last && f_forward && !payload_data[1] && out_data[0]);
    cover (f_drained && f_take);
  end
end
