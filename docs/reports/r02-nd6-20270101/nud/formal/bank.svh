// SPDX-License-Identifier: Apache-2.0
// Bank INDEX. Decisions use the interface, stored data and NUD state only.
assign f_match[INDEX] = vINDEX && ipINDEX == f_ip;
wire f_liveINDEX = vINDEX && ageINDEX < 128;
assign f_hit[INDEX] = f_liveINDEX && ipINDEX == lookup_data;
wire f_changedINDEX = f_option && f_mac != macINDEX;
wire f_installINDEX = (f_replace && rr == INDEX) ||
    (learn_valid && f_initial && f_match[INDEX] && !f_liveINDEX);
wire f_existingINDEX = learn_valid && (f_initial || f_update) && f_match[INDEX] && f_liveINDEX;
wire f_writeINDEX = f_installINDEX ||
    (f_existingINDEX && f_changedINDEX && (f_ns || f_override));
wire f_confirmINDEX = f_existingINDEX && !f_ns && !f_stale &&
    (f_override || !f_changedINDEX);
wire f_cancelINDEX = f_writeINDEX || f_confirmINDEX || flush || !f_liveINDEX;
wire f_useINDEX = nd_used && nud_selected[INDEX] && f_liveINDEX &&
    staleINDEX && !nud_active[INDEX];
wire f_departINDEX = nud_pending[INDEX] && nud_status[1];
wire f_dropINDEX = nud_active[INDEX] && nud_countINDEX == 3 && nud_timerINDEX == 0 &&
    nud_status[2] && !(learn_valid && f_match[INDEX]);
assign f_due[INDEX] = nud_active[INDEX] && !f_cancelINDEX &&
    nud_timerINDEX == 0 && nud_countINDEX < 3;
wire [1:0] f_rankINDEX = INDEX - nud_rr;
wire f_selectINDEX = f_lookup ? f_hit[INDEX] : (nud_selected[INDEX] && !nd_used);
wire f_pendingINDEX = !nud_status[1] && (nud_pending[INDEX] || (f_take && nud_offer[INDEX]));

reg [7:0] f_ageINDEX;
reg [47:0] f_macINDEX;
reg f_staleINDEX, f_routerINDEX;
reg [28:0] f_timerINDEX;
reg [1:0] f_countINDEX;
always @* begin
  f_macINDEX = macINDEX;
  f_routerINDEX = routerINDEX;
  f_staleINDEX = staleINDEX;
  f_ageINDEX = ageINDEX + (ageINDEX < 128 && f_tick);
  if (f_ageINDEX >= reachINDEX && f_tick && f_liveINDEX)
    f_staleINDEX = 1;
  if (f_useINDEX || nud_active[INDEX]) f_ageINDEX = 0;
  if (f_dropINDEX) f_ageINDEX = 128;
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

  f_timerINDEX = nud_timerINDEX - (nud_timerINDEX != 0);
  f_countINDEX = nud_countINDEX;
  if (f_useINDEX) f_timerINDEX = DELAY_LAST;
  if (f_departINDEX) begin
    f_countINDEX = f_countINDEX + 1;
    f_timerINDEX = PROBE_LAST;
  end
  if (f_cancelINDEX || f_dropINDEX) begin
    f_timerINDEX = 0;
    f_countINDEX = 0;
  end
end
always @(posedge clk_net) begin
  assert (ageINDEX <= 128);
  if (f_lookup && f_hit[INDEX]) assert (rsp_data == {1'b1,macINDEX,routerINDEX});
  if (f_offer && f_winner[INDEX]) assert ({nud_ip,nud_mac} == {ipINDEX,macINDEX});
  if (f_liveINDEX && !staleINDEX) assert (reachINDEX >= 16 && reachINDEX <= 45 && ageINDEX < reachINDEX);
  if (nud_active[INDEX]) begin
    assert (f_liveINDEX && staleINDEX && ageINDEX == 0);
    assert (nud_timerINDEX <= (nud_countINDEX == 0 ? DELAY_LAST : PROBE_LAST));
  end else assert (nud_timerINDEX == 0 && nud_countINDEX == 0);
  if (nud_pending[INDEX] || nud_offer[INDEX])
    assert (nud_active[INDEX] && nud_countINDEX < 3 && nud_timerINDEX == 0);

  if (f_valid) begin
    if ($past(rst_net || flush)) begin
      assert (!vINDEX && !staleINDEX && !routerINDEX && ageINDEX == 0);
      assert (!nud_active[INDEX] && !nud_selected[INDEX] && !nud_pending[INDEX] && !nud_offer[INDEX]);
    end else begin
      // A losing, eligible bank moves strictly nearer the head on
      // each accepted offer. Hence at most three losses while eligible.
      if ($past(f_take && f_waiting[INDEX] && !nud_offer[INDEX]))
        assert (f_rankINDEX < $past(f_rankINDEX));
      if ($past(learn_valid && f_update && f_match[INDEX] && !f_liveINDEX))
        assert ({ageINDEX,routerINDEX,macINDEX,staleINDEX} == $past({ageINDEX,routerINDEX,macINDEX,staleINDEX}));
      assert (vINDEX == $past(vINDEX || f_installINDEX));
      assert (ipINDEX == $past(f_installINDEX ? f_ip : ipINDEX));
      assert (macINDEX == $past(f_macINDEX));
      assert (reachINDEX == $past((f_writeINDEX || f_confirmINDEX) ? f_lifetime : reachINDEX));
      assert (routerINDEX == $past(f_routerINDEX));
      assert (staleINDEX == $past(f_staleINDEX));
      assert (ageINDEX == $past(f_ageINDEX));
      assert (nud_timerINDEX == $past(f_timerINDEX));
      assert (nud_countINDEX == $past(f_countINDEX));
      assert (nud_pending[INDEX] == $past(f_pendingINDEX && !f_cancelINDEX));
      assert (nud_offer[INDEX] == $past(f_offer && f_winner[INDEX]));
      assert (nud_active[INDEX] == $past((nud_active[INDEX] || f_useINDEX) && !f_cancelINDEX && !f_dropINDEX));
      assert (nud_selected[INDEX] == $past(f_selectINDEX && !f_cancelINDEX && !f_dropINDEX));
    end
  end
end
