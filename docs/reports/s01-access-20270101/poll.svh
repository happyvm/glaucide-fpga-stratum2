// SPDX-License-Identifier: Apache-2.0
// Observe the first use of a clean IPv4 lane by the server.
wire clean4 = !uarb4_st && !q4_rx_valid && !y4_rx_valid &&
    !uq4_rx_valid && !uy4_rx_valid && udp4_tx_st == 0;
wire ok_poll_budget = poll4 <= 192 && poll6 <= 192 && wait_budget <= 192 &&
    (!route_delay || route_st);
wire ok_poll_choice = (!cq4_rx_valid || reserve || uarb4_st || q4_rx_valid || |poll4)
    && (|poll4) == cq4_rx_ready;
wire ok_poll_header = route_st || !q4_rx_valid;
reg [2:0] stage = 0;
reg [8:0] age = 0;
always @(posedge clk_net) begin
  if (rst_net) stage <= 0;
  else if (q4_open || q6_open)
    stage <= (clean4 && !(|poll4)) ? (q4_open ? 1 : 4) : 0;
  else if (!reserve) stage <= 0;
  else if (stage == 1) stage <= 2;
  else if (stage == 2) stage <= 3;
  else if (stage == 3 && uq4_word && uy4_tx_data[1]) stage <= 4;
  if (q4_open || q6_open) age <= 1;
  else if (stage && stage < 4) age <= age + 1;
end
wire ok_poll_stage = stage <= 4;
wire ok_poll_first = stage != 1 || (q4_rx_valid && !uarb4_st && !y4_rx_valid &&
    !uq4_rx_valid && !uy4_rx_valid && !udp4_tx_st && (!reserve || q4_rx_ready));
wire ok_poll_second = stage != 2 || (uq4_rx_valid && !uy4_rx_valid && !udp4_tx_st);
wire ok_poll_collect = stage != 3 || (!uq4_rx_valid && udp4_tx_st == 1);
wire ok_poll_relay = (stage != 2 && stage != 3) || (!q4_rx_valid && uarb4_st &&
    !uarb4_gr && uy4_tx_ready && (!y4_rx_valid || y4_rx_ready));
wire ok_poll_space = !stage || stage == 4 || (y4_tx_ready && !route_fam);
wire ok_poll_idle = stage != 4 || (!uarb4_st && !q4_rx_valid && !y4_rx_valid &&
    !q4_left && (!cq4_rx_valid || reserve || |poll4));
// Extra cycle for starting the stream and another for restarting after signing.
wire [7:0] signing_cost = !rm_rx_valid && rm_left > 5 && server_length == 68 ?
    8'd121 : pause_left;
wire [10:0] cost = 11'd1 + route_delay + q4_left + signing_cost +
    (q4_left != 0 && (pause_left != 0 || !rp_rx_valid));
wire ok_poll_bound = !stage || stage == 4 || (age + cost <= 333 && age > 0);
wire ok_poll_dry = q4_rx_valid || uq4_rx_valid || uarb4_st || udp4_tx_st != 0 ||
    (clean4 && q4_left == 0);
