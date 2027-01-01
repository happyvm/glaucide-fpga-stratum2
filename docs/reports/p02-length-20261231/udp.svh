// SPDX-License-Identifier: Apache-2.0
wire [4:0] from_server@F = uarb@F_gr ? 0 : uq@F_left;
wire [4:0] from_client@F = uarb@F_gr ? uq@F_left : 0;
wire ok_arb@F = uarb@F_st == (uq@F_left != 0);
wire [15:0] collect@F = udp@F_tx_st == 1 ? ((udp@F_tx_len - udp@F_tx_n) >> 2) : 0;
wire ok_udp@F = udp@F_tx_st <= 6 && (udp@F_tx_st == 0 ||
    ((udp@F_tx_len == 48 || udp@F_tx_len == 68) &&
     (udp@F_tx_st == 1 ? udp@F_tx_n < udp@F_tx_len && udp@F_tx_n[1:0] == 0 &&
       !udp@F_tx_abort : udp@F_tx_n == udp@F_tx_len)));
wire ok_take@F = !(uy@F_rx_valid && uy@F_rx_ready) ||
    (udp@F_tx_st == 1 && uy@F_rx_data[5:2] == 15 &&
     uy@F_rx_data[1] == (udp@F_tx_n + 4 == udp@F_tx_len));
wire ok_ip@F = !ut@Fr_tx_valid || (ut@Fr_tx_ready && ut@Fr_tx_data@LEN == udp@F_tx_len + 8);
wire ok_oc@F = udp@F_tx_st != 3 || (udp@F_tx_oc[1:0] == 0 && udp@F_tx_oc < udp@F_tx_len + 8);
wire ok_ipword@F = !ut@Fp_tx_valid || (ut@Fp_tx_ready && ut@Fp_tx_data[5:2] == 15 &&
    ut@Fp_tx_data[1] == (udp@F_tx_oc + 4 == udp@F_tx_len + 8) &&
    ut@Fp_tx_data[0] == (ut@Fp_tx_data[1] && udp@F_tx_abort));
wire ok_choose@F = uq@F_open == (q@F_rx_ready || cq@F_rx_ready) &&
    !(q@F_rx_ready && cq@F_rx_ready) &&
    (!q@F_rx_ready || (q@F_rx_valid && uq@F_tx_data == q@F_rx_data)) &&
    (!cq@F_rx_ready || (cq@F_rx_valid && uq@F_tx_data == cq@F_rx_data));
wire ok_relay@F = uq@F_word == (y@F_rx_ready || cy@F_rx_ready) &&
    (!y@F_rx_ready || (!uarb@F_gr && y@F_rx_valid && uy@F_tx_data == y@F_rx_data)) &&
    (!cy@F_rx_ready || (uarb@F_gr && cy@F_rx_valid && uy@F_tx_data == cy@F_rx_data));
// Follow the accepted datagram through UDP, including any final error bit.
reg poison@F = 0;
reg [6:0] advertised@F = 0;
reg [6:0] sent@F = 0;
always @(posedge clk_net) begin
  if (rst_net) begin
    poison@F <= 0;
    advertised@F <= 0;
    sent@F <= 0;
  end else begin
    if (uq@F_rx_valid && uq@F_rx_ready) begin
      advertised@F <= uq@F_rx_data[6:0] + 8;
      poison@F <= 0;
    end
    if (uy@F_rx_valid && uy@F_rx_ready) poison@F <= uy@F_rx_data[0];
    if (ut@Fr_tx_valid && ut@Fr_tx_ready) sent@F <= advertised@F;
    if (ut@Fp_tx_valid && ut@Fp_tx_ready) sent@F <= sent@F - 4;
  end
end
wire ok_saved@F = udp@F_tx_st == 0 ||
    (advertised@F == udp@F_tx_len + 8 && poison@F == udp@F_tx_abort);
wire ok_count@F = (udp@F_tx_st == 3) == (sent@F != 0) &&
    (!sent@F || sent@F + 9'd0 + udp@F_tx_oc == advertised@F);
wire ok_emit@F = ut@Fr_tx_valid == (udp@F_tx_st == 2 && ut@Fr_tx_ready) &&
    ut@Fp_tx_valid == (sent@F != 0 && ut@Fp_tx_ready) &&
    (!ut@Fp_tx_valid || (ut@Fp_tx_data[1] == (sent@F == 4) &&
      ut@Fp_tx_data[0] == (poison@F && sent@F == 4)));
reg [31:0] ports@F = 0;
always @(posedge clk_net) if (uq@F_rx_valid && uq@F_rx_ready)
  ports@F <= uq@F_rx_data[47:16];
wire ok_ports@F = udp@F_tx_st == 0 || ports@F == {udp@F_tx_sport,udp@F_tx_dport};
wire ok_hdr@F = udp@F_tx_st != 3 ||
    (udp@F_tx_oc == 0 ? udp@F_tx_hd[63:16] == {ports@F,9'd0,advertised@F} :
     udp@F_tx_oc != 4 || udp@F_tx_hd[63:48] == advertised@F);
wire ok_bytes@F = !ut@Fp_tx_valid ||
    ((sent@F != advertised@F || ut@Fp_tx_data[37:6] == ports@F) &&
     (sent@F + 4 != advertised@F || ut@Fp_tx_data[37:22] == advertised@F));
wire ok_service@F = uq@F_word ==
    (uarb@F_st && uy@F_tx_ready && (uarb@F_gr ? cy@F_rx_valid : y@F_rx_valid)) &&
    uy@F_rx_ready == (udp@F_tx_st == 1 && uy@F_rx_valid) &&
    uq@F_rx_ready == (udp@F_tx_st == 0 && uq@F_rx_valid);
