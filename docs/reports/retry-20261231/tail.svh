// SPDX-License-Identifier: Apache-2.0
// Local ranking function from acceptance of byte 40 to the end of the
// client payload. Static family and authentication choice for this packet.
wire pay_tail = is_pay && k[1:0] == 0 && k >= 40 && k <= (cmac ? 64 : 44);
wire signing = cmac && is_sign && k == 48 && aes_round >= 1 && aes_round <= 10 && aes_block <= 2;
wire active_tail = pay_tail || signing;
wire [7:0] remaining_sign = 125 - 40 * aes_block - 4 * (aes_round - 1) - aes_column;
wire [7:0] remaining_pay = !cmac ? 12 - (k >> 2) :
        (k < 48 ? 137 - (k >> 2) : 17 - (k >> 2));
wire [7:0] rank = signing ? remaining_sign : remaining_pay;
wire room = s_v6 ? pay6_ready : pay4_ready;
wire expected_send = pay_tail && room;
wire expected_last = expected_send && rank == 1;
wire accepted = pay4_valid || pay6_valid;
wire last_flag = s_v6 ? pay6_data[1] : pay4_data[1];
wire terminal = accepted && last_flag;
reg was_active, was_last;
reg [7:0] expected_rank;
always @(posedge clk_net) begin
    was_active <= active_tail && !rst_net;
    was_last <= expected_last;
    expected_rank <= rank - (signing || expected_send);
end
(* keep *) wire checked =
    (!w_t40 || (active_tail && rank == (cmac ? 127 : 2))) &&
    (!active_tail || (rank > 0 && rank <= 127 && terminal == expected_last &&
        w_sent == terminal && pay4_valid == (expected_send && !s_v6) &&
        pay6_valid == (expected_send && s_v6))) &&
    (!was_active || (was_last ? is_scan : (active_tail && rank == expected_rank)));
endmodule
