// SPDX-License-Identifier: Apache-2.0
// An upstream that ever contributed a sample must observe the full
// 128-tick floor after any subsequent rebase. No time input constraints.
(* anyconst *) reg [1:0] row;
reg served=0, locked=0;
wire here=ix==row;
wire [31:0] elapsed=now_t-m_tm[row][95:64];
always @(posedge clk_net) begin
  assume(up0_en && up1_en && up2_en && up3_en);
  assert(!m_fl[row][0] || m_fl[row][2]);
  if (rst_net) begin served<=0; locked<=0; end
  else begin
    if ((samples_valid || w_sent) && here) served<=1;
    locked<=(here && w_rebase && served) || (locked && elapsed<128);
    assert(!(is_c2 || is_smp) || !here || f_sent);
    assert(!served || (m_fl[row][2] && active));
    assert(!served || !scan_action[0]);
    assert(active || !(|tx_anchor || |awaiting_tx));
    assert(active || !(is_lkp || is_lwt || is_req || is_pay || is_sign || is_c2 || is_smp));
    assert(!scan_decide || active || !scan_action[4:3]);
    assert(!samples_valid || !here || (f_sent && active));
    assert(!samples_valid || samples_data[363:362]==ix);
    assert(!w_rebase || (tm_we && tm_wd[95:64]==now_t));
    if (locked) begin
      assert(served);
      assert(!(awaiting_tx[row] || tx_anchor[row]));
      assert(!m_fl[row][1:0]);
      if (here) begin
        assert(!(is_lkp || is_lwt || is_req || is_pay || is_sign));
        assert(!scan_decide || !scan_action[4:3]);
        assert(!(send_q4 || send_q6));
        assert(!tm_we || tm_wd[95:64]==now_t);
      end
    end
  end
end
endmodule
