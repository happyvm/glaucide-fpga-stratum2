// SPDX-License-Identifier: Apache-2.0
// Reference queue with an independent occupancy counter and order.
reg [1:0] f_count = 0;
reg [W-1:0] f_first = 0, f_second = 0;
wire f_push = tx_valid && tx_ready;
wire f_pop = rx_valid && rx_ready;
always @(posedge clk) begin
  if (rst) begin
    f_count <= 0;
    f_first <= 0;
    f_second <= 0;
  end else begin
    assert (f_count <= 2);
    assert (head_v == (f_count >= 1));
    assert (tail_v == (f_count == 2));
    assert (rx_valid == (f_count != 0));
    assert (tx_ready == (f_count < 2));
    if (rx_valid) assert (rx_data == f_first);
    if (f_count == 2) assert (tail == f_second);
    f_count <= f_count + f_push - f_pop;
    if (f_pop) f_first <= f_second;
    if (f_push) begin
      if (f_count == 0 || f_pop) f_first <= tx_data;
      else f_second <= tx_data;
    end
    cover (f_count == 2 && tx_valid && f_pop && !f_push);
    cover (f_count == 1 && f_pop && f_push);
    cover (f_count == 2 && !rx_ready && tx_valid);
  end
end
