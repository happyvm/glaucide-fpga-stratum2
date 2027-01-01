// SPDX-License-Identifier: Apache-2.0
// Local receive timestamp and confirmed launch timestamp, 32.32 format.
// The proof uses the conservative gap derived from the SYS increment range.
// The subtraction and zero repair are checked against the generated modules.
module grid(input clk, input [63:0] rx_raw, tx_raw);
  wire [63:0] distance = rx_raw - tx_raw;
  wire [63:0] stamp_rx = rx_raw - 64'd494;
  wire [63:0] local_t2 = stamp_rx == 0 ? 64'd1 : stamp_rx;
  wire [63:0] confirmed_t3 = tx_raw - 64'd86;
  always @(posedge clk) begin
    assume (distance <= 387 || distance >= 429);
    assert (local_t2 != confirmed_t3);
    assert (local_t2 != 0);
    cover (distance == 387 && stamp_rx == 0);
    cover (distance == 429 && stamp_rx == 0);
    cover (distance == 0 && confirmed_t3 != 0);
    cover (tx_raw > rx_raw && distance == 387);
  end
endmodule
