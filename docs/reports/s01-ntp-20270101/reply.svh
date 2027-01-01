// SPDX-License-Identifier: Apache-2.0
// Observe every launch on a clean lane. An intervening opening or a
// new launch ends the observation, never assumed away in this cone.
// The router and credit invariants exclude either before publication.
wire clear@F = !uarb@F_st && !q@F_rx_valid && !y@F_rx_valid &&
    !uq@F_rx_valid && !uy@F_rx_valid && !udp@F_tx_st;
wire ok_clear@F = q@F_rx_valid || uq@F_rx_valid || uarb@F_st ||
    udp@F_tx_st!=0 || (clear@F && q@F_left==0);
reg [3:0] step@F=0;
reg [8:0] elapsed@F=0;
always @(posedge clk_net) begin
    if (rst_net) step@F<=0;
    else if (q4_open || q6_open)
        step@F<=q@F_open && clear@F && !(|poll@F) ? 1 : 0;
    else if (!reserve || step@F==8) step@F<=0;
    else if (step@F!=0 && (step@F!=3 || (uq@F_word && uy@F_tx_data[1])))
        step@F<=step@F+1;
    if (q@F_open) elapsed@F<=1;
    else if (step@F) elapsed@F<=elapsed@F+1;
end
wire ok_first@F = step@F!=1 || (q@F_rx_valid && !uarb@F_st && !y@F_rx_valid &&
    !uq@F_rx_valid && !uy@F_rx_valid && !udp@F_tx_st && (!reserve || q@F_rx_ready));
wire ok_second@F = step@F!=2 || (uq@F_rx_valid && !uy@F_rx_valid && !udp@F_tx_st);
wire ok_coll@F = step@F!=3 || (!uq@F_rx_valid && udp@F_tx_st==1);
wire ok_pass@F = (step@F!=2 && step@F!=3) || (!q@F_rx_valid && uarb@F_st &&
    !uarb@F_gr && uy@F_tx_ready && (!y@F_rx_valid || y@F_rx_ready));
wire ok_room@F = !step@F || step@F>=4 || (y@F_tx_ready && route_fam==@V);
wire [10:0] remaining@F = 11'd1 + route_delay + q@F_left + signing_cost +
    (q@F_left!=0 && (pause_left!=0 || !rp_rx_valid));
wire ok_budget@F = !step@F || step@F>=4 ||
    (elapsed@F + remaining@F <= 333 && elapsed@F>0);
wire ok_age@F = step@F<=8 && (step@F<4 || (elapsed@F>0 && elapsed@F<=329+step@F));
wire ok_end@F = step@F!=4 || (collect@F==1 && uy@F_rx_ready && uy@F_rx_data[1]);
wire ok_sum@F = step@F<5 || step@F==8 || udp@F_tx_st+1==step@F;
wire ok_pub@F = step@F!=8 || (udp@F_tx_st==2 && (ut@Fr_tx_valid || !ut@Fr_tx_ready));
wire ok_free@F = step@F<4 || (!route_st && !uarb@F_st);
// Final accepted server word, including the two relay channels and
// the four checksum/descriptor cycles. Stop at the same boundaries.
reg [2:0] tail@F=0;
always @(posedge clk_net) begin
    if (rst_net || q4_open || q6_open || !reserve || !step@F) tail@F<=0;
    else if (rm_word && rm_left==1) tail@F<=1;
    else if (tail@F) tail@F<=tail@F+1;
end
wire ok_final@F = !(step@F && rm_word && rm_left==1) ||
    (step@F==3 && !tail@F && q@F_left!=0 && q@F_left<=2);
wire ok_tail1_@F = tail@F!=1 || (step@F==3 && q@F_left==1 && q@F_word);
wire ok_tail2_@F = tail@F!=2 || (step@F==3 && uq@F_word && uy@F_tx_data[1]);
wire ok_tail3_@F = tail@F<3 || step@F==tail@F+1;
