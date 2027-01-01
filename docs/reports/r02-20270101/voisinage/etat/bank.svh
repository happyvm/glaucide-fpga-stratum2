// SPDX-License-Identifier: Apache-2.0
// INDEX expands to the bank index. No shadow copy of the replacement policy.
assign f_match[INDEX] = vINDEX && ipINDEX == learn_data[177:50];
assign f_update[INDEX] = wINDEX;
wire f_hitINDEX = vINDEX && ageINDEX < 128 && ipINDEX == lookup_data;
wire f_usedINDEX = f_lookup && f_hitINDEX && staleINDEX;
wire [7:0] f_nextINDEX = ageINDEX + (f_tick && ageINDEX < 128);
wire [7:0] f_expectedINDEX = f_usedINDEX && f_nextINDEX < 122 ? 122 : f_nextINDEX;
always @(posedge clk_net) begin
  assert (ageINDEX <= 128);
  assert (kINDEX == f_hitINDEX);
  if (f_lookup && f_hitINDEX) assert (rsp_data == {1'b1,macINDEX});
  if (f_lookup && vINDEX && ipINDEX == lookup_data && ageINDEX == 128) assert (rsp_data == 0);
  if (f_valid) begin
    if ($past(rst_net || flush)) begin
      assert (!vINDEX && !staleINDEX && !routerINDEX && ageINDEX == 0);
    end else if ($past(wINDEX)) begin
      assert (vINDEX && ageINDEX == 0);
      assert ({ipINDEX,macINDEX,staleINDEX,routerINDEX} == $past(learn_data));
    end else begin
      assert ({vINDEX,ipINDEX,macINDEX,routerINDEX} == $past({vINDEX,ipINDEX,macINDEX,routerINDEX}));
      assert (staleINDEX == $past(staleINDEX && !f_usedINDEX));
      assert (ageINDEX == $past(f_expectedINDEX));
      if ($past(f_usedINDEX)) assert (ageINDEX >= 122 && !staleINDEX);
      if ($past(vINDEX && ageINDEX >= 122))
        assert (ageINDEX == $past(f_nextINDEX));
    end
  end
end
