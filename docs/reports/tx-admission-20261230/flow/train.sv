// SPDX-License-Identifier: Apache-2.0
// Cover only. One complete datagram, blocked once before its IP descriptor
// and once before its last payload beat. All words have four bytes.
module train(input clk_net);
  (* anyconst *) reg [1:0] example;
  wire [7:0] words = example == 0 ? 12 : example == 1 ? 17 : example == 2 ? 32 : 33;
  wire [7:0] kept = words == 33 ? 32 : words;
  wire [15:0] bytes = {6'd0, words, 2'd0};
  wire [15:0] packet = 16'd8 + {6'd0, kept, 2'd0};
  reg [7:0] step = 0;
  wire [7:0] blocked = words + kept + 7;
  wire [@OUT@-1:0] ip_req_data;
  wire [37:0] ip_payload_data;
  wire req_ready, payload_ready, ip_req_valid, ip_payload_valid;
  wire ip_req_ready = step != words + 4;
  wire ip_payload_ready = step != blocked;
  @UNIT@ dut(
    .clk_net(clk_net), .rst_net(1'b0), .rst(1'b0), @LOCAL@
    .req_valid(step == 0), .req_ready(req_ready),
    .req_data({{(@IN@-16){1'b0}}, bytes}),
    .payload_valid(step > 0 && step <= words), .payload_ready(payload_ready),
    .payload_data({32'd0, 4'hf, step == words, 1'b0}),
    .ip_req_ready(ip_req_ready), .ip_req_valid(ip_req_valid), .ip_req_data(ip_req_data),
    .ip_payload_ready(ip_payload_ready), .ip_payload_valid(ip_payload_valid),
    .ip_payload_data(ip_payload_data)
  );
  reg accepted = 0, announced = 0, done = 0;
  reg [7:0] received = 0, forwarded = 0;
  always @(posedge clk_net) begin
    step <= step + 1;
    if (step == 0 && req_ready) accepted <= 1;
    if (payload_ready && step > 0 && step <= words) received <= received + 1;
    if (ip_req_valid && ip_req_ready && ip_req_data[@SHIFT@ +: 16] == packet &&
        step == words + 5 && accepted && received == words) announced <= 1;
    if (ip_payload_valid && ip_payload_ready) begin
      forwarded <= forwarded + 1;
      if (announced && step == blocked + 1 && forwarded == kept + 1 &&
          ip_payload_data[1] && ip_payload_data[0] == (words == 33)) done <= 1;
    end
    cover (done && words == 12);
    cover (done && words == 17);
    cover (done && words == 32);
    cover (done && words == 33);
  end
endmodule
