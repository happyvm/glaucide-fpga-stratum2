// SPDX-License-Identifier: Apache-2.0
wire signing = server_st == 7;
wire streaming = server_st == 3;
wire ok_server = (rm_left != 0) == (streaming || signing) &&
    (!rm_left || (server_k[1:0] == 0 && server_k + 8'd4 * rm_left == server_length));
wire ok_sign = !signing || (server_length == 68 && server_k == 48 &&
    server_aes_block >= 1 && server_aes_block <= 3 &&
    server_aes_round >= 1 && server_aes_round <= 10);
wire ok_server_ready = rm_open == (server_st == 2 && !server_stale && rm_tx_ready) &&
    rm_word == (streaming && rp_tx_ready);
wire ok_guard = !rm_word || !rp_tx_data[1] || !server_tx_guard || rp_tx_data[0];
wire ok_client = !client_s_v6 && client_length == 48 && !cq6_left &&
    (cq4_left != 0) == (client_st == 9) && client_st != 10 &&
    (!cq4_left || (client_k[1:0] == 0 && client_k + 8'd4 * cq4_left == 48));
wire ok_client_ready = cq4_word == (client_st == 9 && cy4_tx_ready);
wire [5:0] route_left = {1'b0,q4_left} + q6_left;
wire ok_route = (q4_left != 0) == (route_st && !route_fam) &&
    (q6_left != 0) == (route_st && route_fam);
// The signature pause follows word 12 and must end after 3*10*4 cycles.
reg [7:0] pause_left = 0;
always @(posedge clk_net) begin
  if (rst_net) pause_left <= 0;
  else if (rm_word && rm_left == 6 && server_length == 68) pause_left <= 120;
  else if (pause_left != 0) pause_left <= pause_left - 1;
end
wire ok_pause = signing == (pause_left != 0) &&
  (!signing || pause_left == 120 - (server_aes_block-1)*40 -
    (server_aes_round-1)*4 - server_aes_column);
wire ok_route_header = (rm_rx_valid && rm_rx_ready) == (q4_open || q6_open) &&
  (!q4_open || (!rm_rx_data[352] && q4_tx_data[47:0] == rm_rx_data[47:0])) &&
  (!q6_open || (rm_rx_data[352] && q6_tx_data[47:0] == rm_rx_data[47:0]));
wire ok_route_word = (rp_rx_valid && rp_rx_ready) == (q4_word || q6_word) &&
  (!q4_word || (!route_fam && y4_tx_data == rp_rx_data)) &&
  (!q6_word || (route_fam && y6_tx_data == rp_rx_data));
reg selected_family = 0;
always @(posedge clk_net) if (rm_open) selected_family <= rm_tx_data[352];
wire ok_family = !rm_rx_valid || rm_rx_data[352] == selected_family;
wire ok_ports = (!rm_open || rm_tx_data[47:32] == 123) &&
    (!cq4_open || cq4_tx_data[31:16] == 123);
wire ok_client_header = !cq6_open && cq4_open ==
    (client_st == 8 && !client_rebase_n && cq4_tx_ready);
wire ok_route_service = (q4_word || q6_word) ==
    (route_st && !route_delay && rp_rx_valid && (route_fam ? y6_tx_ready : y4_tx_ready));
// A transient guard after admission must survive a stall or signing pause.
reg guarded = 0;
always @(posedge clk_net) begin
  if (rst_net || rm_open || (rm_word && rm_left == 1)) guarded <= 0;
  else if (rm_left && server_tx_guard) guarded <= 1;
end
wire ok_guard_saved = !guarded || (rm_left && server_abort_reply && server_rx_stale);
wire ok_guard_last = !guarded || !rm_word || rm_left != 1 || rp_tx_data[0];
