// SPDX-License-Identifier: Apache-2.0
// Observe the complete return path in the generated board wiring.
module return_formal;
  reg [4:0] ticks = 0;
  reg clk = 0, clk_net = 0, half = 0;
  (* anyconst *) wire first;
  always @($global_clock) begin
    if (ticks != 31) ticks <= ticks + 1;
    clk <= !clk;
    half <= !half;
    if (half) clk_net <= !clk_net;
  end
  wire rst = ticks < (first ? 12 : 8);
  wire rst_net = ticks < (first ? 8 : 12);
  (* anyseq *) wire [139:0] st_tx_data;
  (* anyseq *) wire st_tx_valid;
  wire st_tx_ready, st_rx_valid, st_rx_ready;
  wire net_st_tx_valid, net_st_tx_ready, net_st_rx_valid, net_st_rx_ready;
  wire [139:0] st_rx_data, net_st_tx_data, net_st_rx_data;
  wire [127:0] tx_stamp;
  wire [11:0] stamp_present;
  wire client_present;
  // INSERT_INSTANCES

  reg [139:0] saved = 0;
  reg outstanding = 0;
  reg [2:0] acked = 0, taken = 0;
  always @(posedge clk) begin
    if (rst) begin
      outstanding <= 0;
      acked <= 0;
    end else begin
      assert(st_rx_valid == outstanding);
      assert(st_tx_ready == !outstanding);
      if (outstanding) assert(st_rx_data == saved);
      if (st_tx_valid && st_tx_ready) begin
        saved <= st_tx_data;
        outstanding <= 1;
      end
      if (st_rx_ready) begin
        assert(outstanding && taken == acked + 3'd1);
        outstanding <= 0;
        acked <= acked + 1;
      end
    end
  end

  reg expected = 0;
  reg [139:0] word = 0;
  reg seen_client = 0, seen_server = 0;
  always @(posedge clk_net) begin
    if (rst_net) begin
      taken <= 0;
      expected <= 0;
    end else begin
      assert(net_st_tx_ready == !expected);
      expected <= net_st_tx_valid && net_st_tx_ready;
      if (net_st_tx_valid && net_st_tx_ready) begin
        assert(outstanding && taken == acked);
        assert(net_st_tx_data == saved);
        word <= saved;
        taken <= taken + 1;
      end
      assert(net_st_rx_valid == expected);
      assert(net_st_rx_ready == expected);
      assert(stamp_present[11] == (expected && !word[139]));
      assert(client_present == (expected && word[139]));
      if (expected) begin
        assert(net_st_rx_data == word);
        assert(tx_stamp == word[127:0]);
        if (!word[139]) assert(stamp_present[10:0] == word[138:128]);
        if (word[139]) seen_client <= 1;
        else if (word[127:64] != 0) seen_server <= 1;
      end
    end
  end
  always @($global_clock) if (!rst && !rst_net) begin
    assert(taken == acked || taken == acked + 3'd1);
    cover(seen_client && seen_server && acked == 3 && !outstanding && !expected);
  end
endmodule
