// SPDX-License-Identifier: Apache-2.0
// Independent rotating priority model. Keep the last accepted port across
// idle cycles and select its payload until the accepted last beat.
reg f_open = 0, f_blocked = 0, f_masked = 0;
reg [1:0] f_port = 0;
wire [3:0] f_eligible = {h3_valid,h2_valid,h1_valid,h0_valid && !reserve};
wire [3:0] f_have = {p3_valid,p2_valid,p1_valid,p0_valid};
wire [255:0] f_headers = {h3_data,h2_data,h1_data,h0_data};
wire [151:0] f_words = {p3_data,p2_data,p1_data,p0_data};
wire f_issue = !f_open && hdr_ready && |f_eligible;
wire f_word = f_open && payload_ready && f_have[f_port];
wire [1:0] f_first = f_port + 2'd1;
wire [1:0] f_second = f_port + 2'd2;
wire [1:0] f_third = f_port + 2'd3;
wire [1:0] f_winner = f_eligible[f_first] ? f_first :
                      f_eligible[f_second] ? f_second :
                      f_eligible[f_third] ? f_third : f_port;
always @(posedge clk_net) begin
  if (rst_net) begin
    f_open <= 0;
    f_port <= 0;
    f_blocked <= 0;
    f_masked <= 0;
  end else begin
    assert (f_open == st && f_port == rr);
    if (f_open) assert (gr == f_port);
    assert (hdr_valid == f_issue);
    assert ({h3_ready,h2_ready,h1_ready,h0_ready} ==
            (f_issue ? (4'b0001 << f_winner) : 0));
    if (f_issue) assert (hdr_data == f_headers[64*f_winner +: 64]);
    assert (arp == (h0_valid && h0_ready));
    assert (!arp || (hdr_valid && hdr_ready && !reserve));
    assert (payload_valid == f_word);
    assert ({p3_ready,p2_ready,p1_ready,p0_ready} ==
            (f_word ? (4'b0001 << f_port) : 0));
    if (f_word) assert (payload_data == f_words[38*f_port +: 38]);
    if (hdr_valid && hdr_ready) begin
      f_port <= h0_ready ? 0 : h1_ready ? 1 : h2_ready ? 2 : 3;
      f_open <= 1;
    end
    if (payload_valid && payload_ready && payload_data[1]) f_open <= 0;
    f_blocked <= f_open && f_port == 0 && reserve && p0_valid && !payload_ready;
    f_masked <= reserve && !f_open && h0_valid && hdr_ready && !(|f_eligible);
    cover (f_masked && !reserve && arp);
    cover (h0_valid && reserve && (h1_ready || h2_ready));
    cover (f_blocked && reserve && h1_valid && p0_ready && payload_data[1]);
    cover (f_blocked && reserve && h2_valid && p0_ready && payload_data[1:0] == 3);
  end
end
