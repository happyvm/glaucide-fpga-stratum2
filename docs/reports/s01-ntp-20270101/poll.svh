// SPDX-License-Identifier: Apache-2.0
// An older client transfer blocking a later client descriptor must be
// nearly over. Both client and relay can queue at most two words each.
wire stalled4 = cq4_rx_valid && from_client4!=0;
wire ok_older = !stalled4 || (!uq4_rx_valid && collect4>0 && collect4<=4 &&
    uq4_left<=2 && (uy4_rx_ready || cy4_rx_ready));
wire ok_collect_old = !uq4_rx_valid || !collect4 || (collect4<=2 && uy4_rx_ready);
wire ok_client_progress = !from_client4 || !uy4_tx_ready ||
    (cy4_rx_ready || cq4_word);
wire ok_release = !cq4_rx_valid || !uarb4_st || !uarb4_gr ||
    (uy4_rx_ready || cy4_rx_ready);
wire ok_no_client6 = !cq6_rx_valid && !uarb6_gr && !cy6_rx_valid;
wire ok_next = !cq4_rx_valid || !uarb4_st || !uarb4_gr || !uq4_rx_valid;
wire ok_old_poll = !cq4_rx_ready || (!uq4_rx_valid && collect4<=2);
wire ok_past = !cq4_rx_ready || !collect4 || uy4_rx_ready;
wire ok_t40 = !(cq4_word && client_k==40) ||
    (from_client4 && !uq4_rx_valid && collect4 && collect4<=4 &&
     cy4_tx_ready && uy4_tx_ready);
wire ok_t40ready = !collect4 || !from_client4 || uq4_rx_valid ||
    uy4_rx_ready || cy4_rx_ready || cq4_word;
wire ok_rp_end = !(rm_word && rm_left==1) || (route_st && !route_delay);
wire ok_delay_words = !route_delay || route_left>=12;
// The advertised poll body has exactly twelve words in this profile.
// Word 11 arms the client's timeout, before it crosses the two channels.
reg [2:0] since40=0;
always @(posedge clk_net) begin
    if (rst_net) since40<=0;
    else if (cq4_word && client_k==40) since40<=1;
    else if (since40) since40<=since40+1;
end
wire ok_distinct40 = !(cq4_word && client_k==40) || !since40;
wire ok_next40 = since40!=1 || (collect4 && collect4<=3 && !uq4_rx_valid &&
    from_client4 && cy4_rx_valid && cy4_rx_ready && !cy4_rx_data[1] &&
    cq4_left==1 && cq4_word && uy4_tx_ready);
wire ok_two40 = since40!=2 || (collect4==2 && !uq4_rx_valid && from_client4 &&
    cy4_rx_ready && cy4_rx_data[1] && uy4_rx_ready && uy4_tx_ready);
wire ok_last40 = since40!=3 || (collect4==1 && uy4_rx_ready && uy4_rx_data[1]);
wire ok_finish40 = since40<4 || (since40<7 ? udp4_tx_st==since40 :
    (udp4_tx_st==2 && (ut4r_tx_valid || !ut4r_tx_ready)));
wire ok_stable = !route_st || !(q4_open || q6_open);
wire ok_finish_poll = !stalled4 || cy4_rx_valid;
