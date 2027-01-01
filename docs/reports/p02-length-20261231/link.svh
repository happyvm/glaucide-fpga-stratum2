// SPDX-License-Identifier: Apache-2.0
wire ok_@H_open = !@H_open || (!@H_left && !@H_word &&
    (@H_tx_data[15:0] == 48 || @H_tx_data[15:0] == 68));
wire ok_@H_word = !@H_word || (@H_left != 0 && @Y_tx_data[5:2] == 15 &&
    @Y_tx_data[1] == (@H_left == 1) && (!@Y_tx_data[0] || @Y_tx_data[1]));
wire ok_@H_ready = (!@H_tx_valid || @H_tx_ready) && (!@Y_tx_valid || @Y_tx_ready);

// With two slots and at least twelve words per packet, a second pending
// header cannot overtake the first. A data tail CAN cross a packet boundary.
wire [1:0] @H_buffered = {1'b0,@Y_rx_valid} + !@Y_tx_ready;
wire [5:0] @H_queued = @H_rx_valid ? @H_rx_data[7:2] : 0;
wire ok_@H_queue = @H_tx_ready && (@Y_tx_ready || @Y_rx_valid) &&
    (!@H_rx_valid || ((@H_rx_data[15:0] == 48 || @H_rx_data[15:0] == 68)
     && @S <= @H_buffered));
wire ok_@H_balance = @H_left <= 17 && @S <= 17 &&
    7'd0 + @H_left + @H_buffered == 7'd0 + @S + @H_queued;
wire ok_@H_head = !@Y_rx_valid || (@Y_rx_data[5:2] == 15 &&
    @Y_rx_data[1] == (@S == 1) && (!@Y_rx_data[0] || @Y_rx_data[1]));
wire ok_@H_tail = @Y_tx_ready || (@Y_tail[5:2] == 15 &&
    @Y_tail[1] == (@S == 2) && (!@Y_tail[0] || @Y_tail[1]));
// Independent queues. Compare all word bits, and both ports and length
// after any compression of the metadata. No value check when empty.
reg [47:0] @H_desc = 0;
reg @H_pending = 0;
wire @H_pop = @H_rx_valid && @H_rx_ready;
reg [37:0] @Y_first = 0, @Y_second = 0;
reg [1:0] @Y_used = 0;
wire @Y_pop = @Y_rx_valid && @Y_rx_ready;
always @(posedge clk_net) begin
  if (rst_net) begin
    @H_pending <= 0;
    @Y_used <= 0;
  end else begin
    @H_pending <= @H_open || (@H_pending && !@H_pop);
    if (@H_open) @H_desc <= @H_tx_data[47:0];
    @Y_used <= @Y_used + @H_word - @Y_pop;
    if (@Y_pop) @Y_first <= @Y_second;
    if (@H_word) begin
      if (@Y_used == @Y_pop) @Y_first <= @Y_tx_data;
      else @Y_second <= @Y_tx_data;
    end
  end
end
wire ok_@H_desc = @H_rx_valid == @H_pending &&
    (!@H_pending || (@H_rx_data[47:0] == @H_desc && (!@H_open || @H_pop)));
wire ok_@Y_data = @Y_used == @H_buffered &&
    (@Y_used == 0 || @Y_first == @Y_rx_data) && (@Y_used < 2 || @Y_second == @Y_tail);
