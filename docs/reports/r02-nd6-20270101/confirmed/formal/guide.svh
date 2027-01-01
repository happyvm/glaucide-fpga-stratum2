// SPDX-License-Identifier: Apache-2.0
// Guided witnesses and negative controls only. Hold a second request after
// failure or early success until the resolver takes it.
// Stall the final NS word for three full NET edges on every attempt.
module f_trial(input clk_net);
localparam [127:0] PEER = 128'h20010db8000000000000000000000011;
localparam [127:0] OWN = 128'h20010db8000000010000000000500001;
localparam [127:0] DST = @GROUP@ ? 128'hff020000000000000000000000000001 : OWN;
localparam [47:0] MAC = 48'h020000000011;
localparam [416:0] META = {PEER,DST,8'd58,16'd32,8'd255,MAC,@GROUP@,80'b0};
localparam [255:0] NA = 256'h@DATA@;
reg [7:0] cycle = 0;
reg [3:0] index = 0;
reg [2:0] count = 0, emitted = 0;
reg [2:0] confirmed = 0, sampled = 0;
reg [4:0] lag = 0;
reg toggle = 0;
reg [1:0] pause = 0, backpressure = 0;
wire ready, tx_valid, taken;
wire [37:0] tx_data;
wire [1:0] result;
wire [31:0] word = NA[255 - 32*index -: 32];
wire answer = (@EARLY@ ? count : confirmed) == @COUNT@ && index < 8;
reg again = 0;
always @(posedge clk_net) begin
  cycle <= cycle + 1;
  if (ready) index <= index + 1;
  if (ready && index == 7) backpressure <= @HOLD@;
  else if (backpressure != 0) backpressure <= backpressure - 1;
  if (pause != 0) pause <= pause - 1;
  if (tx_valid && pause == 0) begin
    emitted <= emitted + 1;
    if (emitted == 6) pause <= 3;
    if (tx_data[1]) begin
      count <= count + 1;
      lag <= @LAG@;
    end
  end
  if (lag != 0) lag <= lag - 1;
  if (lag == 1) toggle <= !toggle;
  sampled <= {sampled[1:0],toggle};
  if (sampled[2] != sampled[1]) confirmed <= confirmed + 1;
  again <= result != 0 || (again && !taken);
end
arty_top_core_icmp6 decoder(
  .clk_net(clk_net), .rst_net(cycle == 0), .rst(1'b0),
  .meta_data(META), .meta_valid(index == 0 && answer),
  .payload_data({word,4'hf,index == 7,1'b0}),
  .payload_valid(answer), .payload_ready(ready),
  .local_mac(48'h024e54500001),
  .resolve_data(again ? PEER+1'b1 : @PEER@), .resolve_valid(cycle == 1 || again),
  .resolve_ready(taken), .nd_sfd(toggle),
  .req_ready(1'b1), .out_valid(tx_valid), .out_data(tx_data),
  .out_ready(pause == 0), .learn_ready(backpressure == 0), .nd_result(result)
);
endmodule
