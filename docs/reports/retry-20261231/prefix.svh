// SPDX-License-Identifier: Apache-2.0
// Track each output independently from reset. Saturate at ten nonfinal
// words, as in the grant/collector composition.
reg [3:0] sent4 = 0, sent6 = 0;
always @(posedge clk_net) begin
    if (rst_net) begin
        sent4 <= 0;
        sent6 <= 0;
    end else begin
        if (pay4_valid) sent4 <= pay4_data[1] ? 0 : sent4 < 10 ? sent4 + 1 : 10;
        if (pay6_valid) sent6 <= pay6_data[1] ? 0 : sent6 < 10 ? sent6 + 1 : 10;
    end
end
wire [3:0] preceding = s_v6 ? sent6 : sent4;
wire [3:0] minimum = k >= 40 ? 10 : k[5:2];
(* keep *) wire invariant =
    sent4 <= 10 && sent6 <= 10 &&
    (!is_sign || (cmac && k == 48)) &&
    (!(is_pay || is_sign) || (k[1:0] == 0 && k <= (cmac ? 64 : 44) && preceding >= minimum)) &&
    (!w_t40 || (preceding == 10 && k == 40 &&
        (s_v6 ? (pay6_valid && pay6_ready && !pay6_data[1]) :
                (pay4_valid && pay4_ready && !pay4_data[1]))));
endmodule
