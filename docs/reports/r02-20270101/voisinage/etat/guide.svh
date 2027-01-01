// SPDX-License-Identifier: Apache-2.0
// Witness only. One pending resolution and one full NA, no stalls.
// The solver picks the flags, destination and checksum.
module f_na_guide(input clk_net);
localparam [127:0] PEER = 128'h20010db8000000000000000000000011;
localparam [127:0] OWN = 128'h20010db8000000000000000000000022;
localparam [47:0] MAC = 48'h020000000011;
(* anyconst *) reg [15:0] checksum;
(* anyconst *) reg router, solicited, multicast;
wire [127:0] dst = multicast ? 128'hff020000000000000000000000000001 : OWN;
wire [416:0] meta = {PEER,dst,8'd58,16'd32,8'd255,MAC,multicast,80'b0};
wire [255:0] packet = {16'h8800,checksum,router,solicited,30'b0,PEER,16'h0201,MAC};
reg [5:0] cycle = 0;
reg [3:0] index = 0;
wire ready;
wire [31:0] word = packet[255 - 32*index -: 32];
always @(posedge clk_net) begin
  cycle <= cycle + 1;
  if (ready) index <= index + 1;
end
arty_top_core_icmp6 decoder(
  .clk_net(clk_net), .rst_net(cycle == 0), .rst(1'b0),
  .meta_data(meta), .meta_valid(index == 0 && cycle >= 2),
  .payload_data({word,4'hf,index == 7,1'b0}),
  .payload_valid(index < 8 && cycle >= 2),
  .payload_ready(ready), .local_ll(128'hfe800000000000000000000000000022),
  .local_gua(OWN), .gua_valid(1'b1), .local_mac(48'h020000000022),
  .resolve_data(PEER), .resolve_valid(cycle == 1), .req_ready(1'b1),
  .out_ready(1'b1), .learn_ready(1'b1)
);
endmodule
