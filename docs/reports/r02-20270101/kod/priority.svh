// SPDX-License-Identifier: Apache-2.0
// Acceptance uses RX time, not the clock when CHK finally runs.
wire [31:0] rx_age=rxts[63:32]-sent_s;
wire [31:0] code=hdr[31:0];
wire checking=st==2 && hdr[119:112]==0;
wire actionable=code=="RATE" || code=="DENY" || code=="RSTR";
wire accepted=actionable && oke && m_fl[cs][0] && hdr[122:120]==4 &&
    (hdr[125:123]==3 || hdr[125:123]==4) &&
    !time_rw[15] && time_rw[15:0]==rx_epoch && time_rw[15:0]==request_epoch[cs] &&
    (rx_age[31] || rx_age<2) && rx_confirmed && tx_anchor[cs];
reg checked_kiss, accept, deny, stalled, held_deny;
reg [1:0] selected;
reg [3:0] members;
reg [15:0] tag;
always @(posedge clk_net) begin
    checked_kiss <= !rst_net && checking && !wait_tx;
    accept <= accepted;
    deny <= code!="RATE";
    selected <= cs;
    tag <= st==5 ? miss_epoch : time_rw[15:0];
    members <= server_slots;
    stalled <= !rst_net && st==5 && (kr ^ kd) && !miss_ready;
    held_deny <= kd;
end
(* keep *) wire checked =
    (!checking || (auth==accepted && !send_s && !send_x && !w_dl && !w_rebase &&
       (actionable || (!wait_tx && !fl_we && !tm_we)))) &&
    (!checked_kiss || (accept ?
       (st==5 && kd==deny && kr==!deny && miss_epoch==tag && cs==selected &&
        server_slots==members && !m_fl[selected][0]) :
       (st==0 && !kr && !kd))) &&
    (!stalled || (st==5 && kr==!held_deny && kd==held_deny && miss_epoch==tag &&
       cs==selected && server_slots==members)) &&
    (!take_m || (!w_dl && !w_fire && !w_dis && !w_rebase)) &&
    (!(scan_decide && !sc_dis && s_en && changed) || !(w_dl || w_fire || sc_lkp)) &&
    (!(scan_decide && tx_pending && stamp_present) || !w_dl);
