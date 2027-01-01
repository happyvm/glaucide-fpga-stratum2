// SPDX-License-Identifier: Apache-2.0
// Local witness only. Follow slot zero through lookup, request and reply.
(* anyconst *) reg [1:0] scenario;
reg f_start = 1, ack = 0, metadata = 0, body = 0;
reg [3:0] idx = 0, sent = 0;
reg [63:0] f_nonce = 0;
reg [15:0] port = 0;
reg [95:0] now_ref = 96'd100 << 64;
always @(posedge clk_net) begin
  f_start <= 0;
  now_ref <= now_ref + 96'h55e63b88c2;
  if (req4_valid) port <= req4_data[47:32];
  if (pay4_valid) begin
    sent <= sent + 1;
    if (sent == 10) f_nonce[63:32] <= pay4_data[37:6];
    if (sent == 11) f_nonce[31:0] <= pay4_data[37:6];
  end
  ack <= pay4_valid && pay4_data[1];
  if (ack) metadata <= 1;
  if (meta_ready) begin metadata <= 0; body <= 1; end
  if (rep_ready) begin
    idx <= idx + 1;
    if (idx == 11) body <= 0;
  end
end
wire [31:0] word_ref =
  idx == 0 ? (scenario[1] ? 32'h24000600 : 32'h24010600) :
  idx == 3 && scenario[1] ? 32'h52415445 :
  idx == 6 ? f_nonce[63:32] :
  idx == 7 ? f_nonce[31:0] ^ {31'd0,scenario[0]} :
  idx == 8 || idx == 10 ? 32'd100 :
  idx == 9 ? 32'd22000 :
  idx == 11 ? 32'd25000 : 0;
