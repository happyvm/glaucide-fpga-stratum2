// SPDX-License-Identifier: Apache-2.0
// Track the declared words left to push, independently for each stream.
wire @H_open = @H_tx_valid && @H_tx_ready;
wire @H_word = @Y_tx_valid && @Y_tx_ready;
reg [4:0] @H_left = 0;
always @(posedge clk_net) begin
  if (rst_net) @H_left <= 0;
  else if (@H_open) @H_left <= @H_tx_data[6:2];
  else if (@H_word) @H_left <= @H_left - 1;
end
