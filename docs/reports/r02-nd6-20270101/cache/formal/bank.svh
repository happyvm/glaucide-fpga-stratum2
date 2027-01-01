// SPDX-License-Identifier: Apache-2.0
// One bank, with reads before updates. Only a completion may allocate space.
assign f_match[INDEX] = vINDEX && ipINDEX == f_ip;
wire f_liveINDEX = vINDEX && ageINDEX < 128;
assign f_hit[INDEX] = f_liveINDEX && ipINDEX == lookup_data;
wire f_changedINDEX = f_option && f_mac != macINDEX;
wire f_installINDEX = (f_replace && rr == INDEX) ||
    (learn_valid && f_initial && f_match[INDEX] && !f_liveINDEX);
wire f_existingINDEX = learn_valid && (f_initial || f_update) && f_match[INDEX] && f_liveINDEX;
reg [7:0] f_ageINDEX;
reg [47:0] f_macINDEX;
reg f_staleINDEX, f_routerINDEX;
always @* begin
  f_macINDEX = macINDEX;
  f_routerINDEX = routerINDEX;
  f_staleINDEX = staleINDEX;
  f_ageINDEX = ageINDEX + (ageINDEX < 128 && f_tick);
  if (f_lookup && f_hit[INDEX] && staleINDEX && f_ageINDEX < 122)
    f_ageINDEX = 122;
  if (f_installINDEX) begin
    f_macINDEX = f_mac;
    f_routerINDEX = f_router;
    f_staleINDEX = f_stale;
    f_ageINDEX = 0;
  end else if (f_existingINDEX) begin
    if (f_ns) begin
      if (f_changedINDEX) begin
        f_macINDEX = f_mac;
        f_staleINDEX = 1;
        f_ageINDEX = 0;
      end
    end else if (f_changedINDEX && !f_override) begin
      // An already STALE entry stays STALE. No MAC, role or age refresh.
      f_staleINDEX = 1;
    end else begin
      f_routerINDEX = f_router;
      if (f_changedINDEX) f_macINDEX = f_mac;
      if (!f_stale || f_changedINDEX) begin
        f_staleINDEX = f_stale;
        f_ageINDEX = 0;
      end
    end
  end
end
always @(posedge clk_net) begin
  assert (ageINDEX <= 128);
  if (f_lookup && f_hit[INDEX]) assert (rsp_data == {1'b1,macINDEX,routerINDEX});
  if (f_valid) begin
    if ($past(rst_net || flush)) begin
      assert (!vINDEX && !staleINDEX && !routerINDEX && ageINDEX == 0);
    end else begin
      if ($past(learn_valid && f_update && f_match[INDEX] && !f_liveINDEX))
        assert ({ageINDEX,routerINDEX,macINDEX,staleINDEX} == $past({ageINDEX,routerINDEX,macINDEX,staleINDEX}));
      assert (vINDEX == $past(vINDEX || f_installINDEX));
      assert (ipINDEX == $past(f_installINDEX ? f_ip : ipINDEX));
      assert (macINDEX == $past(f_macINDEX));
      assert (routerINDEX == $past(f_routerINDEX));
      assert (staleINDEX == $past(f_staleINDEX));
      assert (ageINDEX == $past(f_ageINDEX));
    end
  end
end
