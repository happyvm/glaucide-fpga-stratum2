// SPDX-License-Identifier: Apache-2.0
// Observe the input handshakes without referring to the arbiter's winner.
wire [@N-1:0] grants = {@GRANTS};
wire [@N-1:0] beats = {@BEATS};
wire [@N-1:0] offered = {@OFFERS};
reg [@N-1:0] owner = 0;
reg blocked = 0;
always @(posedge clk_net) begin
  assert ((owner & (owner-1'b1)) == 0);
  assert (st == (owner != 0));
  if (st) assert (owner == (@N'b1 << gr));
  assert ((grants & (grants-1'b1)) == 0);
  assert (!grants || !owner);
  assert (@OUT_valid == ((!owner) && (@ELIGIBLE) && @OUT_ready));
  assert (@OUT_valid == (grants != 0));
  assert (!@OUT_valid || @OUT_ready);
  assert (beats == (payload_ready ? owner & offered : 0));
  assert (payload_valid == (beats != 0));
  assert (!reserve || !grants[0]);
  assert (@CONTROL == grants[0]);
  @CHECKS
  if (rst_net) begin
    owner <= 0;
    blocked <= 0;
  end else begin
    if (grants) owner <= grants;
    if (beats && payload_data[1]) owner <= 0;
    if (grants) blocked <= 0;
    if (owner && (owner & offered) && !payload_ready) blocked <= 1;
    cover (blocked && beats && payload_data[1] && payload_data[0]);
    cover (beats && payload_data[1] && !payload_data[0]);
    @COVERS
  end
end
