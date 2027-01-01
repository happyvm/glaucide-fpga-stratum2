// SPDX-License-Identifier: Apache-2.0
// Track the local admission leading to each exported sample. Even an
// interleaved reply requires an anchor for the current upstream request.
reg admitted=0;
reg [15:0] admission_epoch=0;
reg [1:0] slot=0;
always @(posedge clk_net)
  if (rst_net) admitted<=0;
  else begin
    if (w_auth) begin
      admitted<=1;
      admission_epoch<=epoch;
      slot<=ix;
    end else if (!(is_c2 || is_smp)) admitted<=0;
    assert(!w_auth || (anchored && rx_confirmed && !epoch[15]
                      && rx_epoch==epoch && request_epoch[ix]==epoch));
    assert(!(is_c2 || is_smp) || (admitted && admission_epoch==rx_epoch && slot==ix));
    assert(!samples_valid || (admitted && slot==ix && epoch==admission_epoch
                             && samples_data[379:364]==admission_epoch));
  end
(* anyconst *) reg [15:0] watched;
(* anyconst *) reg [1:0] row;
reg was_issued=0, reset_row=0;
always @(posedge clk_net) begin
  assume(up0_en && up1_en && up2_en && up3_en);
  assert(!(is_lkp || is_lwt || is_req || is_pay || is_sign) || active);
  assert(!scan_decide || active || !scan_action[4:3]);
  assert(!is_sign);
end
always @(posedge clk_net)
  if (rst_net) begin was_issued<=0; reset_row<=0; end
  else begin
    if (w_rebase && row==ix && epoch==watched) reset_row<=1;
    if ((send_q4 || send_q6) && row==ix && epoch==watched && reset_row)
      was_issued<=1;
    if (watched!=0) begin
      assert(last_epoch!=watched || rebase_pending[row] || reset_row);
      if (tx_anchor[row] || awaiting_tx[row] || (is_pay && row==ix))
        assert(request_epoch[row]!=watched || (was_issued && reset_row));
      assert(!(is_c2 || is_smp) || slot!=row || admission_epoch!=watched
                                || (was_issued && reset_row));
      assert(!samples_valid || ix!=row || epoch!=watched || was_issued);
    end
  end
endmodule
