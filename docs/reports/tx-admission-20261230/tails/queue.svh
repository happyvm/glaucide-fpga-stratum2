// SPDX-License-Identifier: Apache-2.0
// Independent, handshaked two-slot reference queue. The generated channel
// can speculatively write data, so compare only occupied slots.
wire push = tx_valid && tx_ready;
wire pop = rx_valid && rx_ready;
reg [W-1:0] first = 0, second = 0;
reg [1:0] count = 0;
reg was_full = 0;
always @(posedge clk) begin
  if (rst) begin
    count <= 0;
    was_full <= 0;
  end else begin
    assert (count <= 2);
    assert (rx_valid == (count != 0));
    assert (tx_ready == (count < 2));
    if (count > 0) assert (rx_data == first);
    if (count == 2) assert (tail == second);
    if (push && pop) assert (count == 1);
    count <= count + push - pop;
    if (push && (!count || pop)) first <= tx_data;
    if (push && count && !pop) second <= tx_data;
    if (pop && count == 2) first <= second;
    was_full <= count == 2;
    cover (was_full && push && pop && rx_data != tx_data);
    cover (count == 2 && tx_valid && pop && first != second);
  end
end
