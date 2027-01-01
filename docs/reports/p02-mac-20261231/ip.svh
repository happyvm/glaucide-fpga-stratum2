// SPDX-License-Identifier: Apache-2.0
// Apply the UDP producer contract only to accepted NTP-sized UDP datagrams.
wire [15:0] offered_len = @LENGTH;
wire selected = @PROTO == 17 && (offered_len == 56 || offered_len == 76);
reg watch_datagram = 0;
reg [15:0] size = 0, remaining = 0;
reg [5:0] header = 0;
reg [@BITS-1:0] image = 0;
reg stalled = 0;
wire [@BITS-1:0] snapshot = @SNAPSHOT;
wire accept = req_valid && req_ready;
wire body = watch_datagram && !header;
wire step = body && payload_valid && out_ready;
always @(posedge clk_net) begin
  assert (req_ready == (is_idle && req_valid && hdr_ready));
  assert (hdr_valid == accept);
  if (accept) assert (hdr_data == {@DEST,16'h@TYPE});
  if (watch_datagram) begin
    assert (size == 56 || size == 76);
    assert (len == size && remaining > 0 && remaining <= size && !remaining[1:0]);
    assert (!bad && !is_idle && !is_drain);
    assert (header <= @BYTES && !header[1:0]);
    assert (is_hdr == (header != 0));
    assert (n + remaining == size);
    if (header) begin
      assert (!n && cnt == @BYTES-header);
      assert (image == @SHIFT);
      assert (!payload_ready && out_valid == out_ready);
      if (out_valid) assert (out_data == {image[@BITS-1 -: 32],6'b111100});
    end else begin
      assert (payload_ready == step && out_valid == step);
      if (step) begin
        assume (payload_data[5:2] == 15);
        assume (payload_data[1] == (remaining == 4));
        assume (!payload_data[0] || payload_data[1]);
        assert (out_data == payload_data);
      end
    end
  end
  if (rst_net) begin
    watch_datagram <= 0;
    stalled <= 0;
  end else begin
    if (accept && selected) begin
      watch_datagram <= 1;
      header <= @BYTES;
      size <= offered_len;
      remaining <= offered_len;
      image <= snapshot;
      stalled <= 0;
    end
    if (watch_datagram && header && out_ready) begin
      image <= image << 32;
      header <= header - 4;
    end
    if (body && payload_valid && !out_ready) stalled <= 1;
    if (step) begin
      remaining <= remaining-4;
      if (remaining == 4) watch_datagram <= 0;
      cover (remaining == 4 && size == 56 && stalled && !payload_data[0]);
      cover (remaining == 4 && size == 76 && stalled && payload_data[0]);
    end
  end
end
