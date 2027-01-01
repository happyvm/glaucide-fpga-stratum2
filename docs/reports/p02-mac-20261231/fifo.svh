// SPDX-License-Identifier: Apache-2.0
// Reference two-entry queue for every 38-bit payload channel.
reg [1:0] level = 0;
reg [W-1:0] oldest = 0, newest = 0;
wire put = tx_valid && tx_ready, pop = rx_valid && rx_ready;
always @(posedge clk) begin
  assert (level <= 2);
  assert (rx_valid == (level != 0));
  assert (tx_ready == (level != 2));
  if (level != 0) assert (rx_data == oldest);
  if (level == 2) assert (tail == newest);
  if (rst) level <= 0;
  else begin
    level <= level + put - pop;
    if (pop) oldest <= newest;
    if (put) begin
      if (level == pop) oldest <= tx_data;
      else newest <= tx_data;
    end
    cover (pop && put && rx_data[1] && !tx_data[1]);
    cover (pop && level == 2 && oldest[1] && !newest[1]);
  end
  cover (rst && level == 2);
end
