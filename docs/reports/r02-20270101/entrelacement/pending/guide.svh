// SPDX-License-Identifier: Apache-2.0
// Local Icarus witnesses only, accelerated time and TX progress.
// Two identical identifiers are possible by compensating a fractional
// time advance in the free client input rnd. No physical source assumed.
reg [7:0] guide_ticks = 0;
reg first_sent = 0, second_sent = 0, returned = 0;
integer scenario;
initial if (!$value$plusargs("scenario=%d", scenario)) $fatal(1);
wire start_step = first_sent && scenario == 2;
wire second_instant = guide_ticks >= 41;
assign time_rw = {guide_ticks < 24 ? 64'd0 :
    (second_instant ? 64'h6480000000 : 64'h6400000000),31'd0,start_step};
assign rnd = second_instant ? 64'h80000000 : 0;
assign arp_rsp_valid = is_lwt;
assign arp_rsp_data = 49'b1 << 48;
assign tx_stamp = {m_org[0],64'd77};
assign stamp_present = !returned &&
    ((scenario == 0 && first_sent) || (scenario == 1 && second_sent));
assign tx_period = start_step && (guide_ticks == 37 || guide_ticks == 55);
always @(posedge clk_net) begin
    guide_ticks <= guide_ticks + 1;
    first_sent <= first_sent || w_sent;
    second_sent <= second_sent || (first_sent && w_sent);
    returned <= returned || stamp_present;
    if (grant && waiting && sent_slots[watch]) $display("singleton %0d",guide_ticks);
    if (own_return && !$onehot(same_nonce) && !write_t1) $display("collision %0d",guide_ticks);
    if (w_rebase && waiting && mine && periods == 2) $display("rebase %0d",guide_ticks);
end
endmodule

module tb;
    reg clk_net = 0;
    arty_top_core_client dut(clk_net);
    always #5 clk_net = ~clk_net;
    initial #900 $finish;
endmodule
