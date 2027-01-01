// SPDX-License-Identifier: Apache-2.0
// Accelerated time for witnesses only. Slot zero is served once, its
// confirmation delivered, and an epoch change is then forced at tick 0.
reg [9:0] cycles=0;
reg first=0, returned=0, rebased_once=0, waited=0;
reg [8:0] age=0;
wire [31:0] epoch_tick=age<111 ? 0 : (age<290 ? 127 : 128);
assign time_rw={6'b0,epoch_tick,57'b0,returned};
assign rnd=0;
assign arp_rsp_valid=is_lwt;
assign arp_rsp_data=49'b1<<48;
assign tx_stamp={m_org[0],64'd77};
assign stamp_present=first && !returned;
assign tx_period=0;
always @(posedge clk_net) begin
  cycles<=cycles+1;
  if (here && w_sent) first<=1;
  if (stamp_present) returned<=1;
  if (here && w_rebase && served) begin
    rebased_once<=1;
    $display("rebase %0d %0d",cycles,f_sent);
  end
  if (rebased_once && age<300) age<=age+1;
  if (rebased_once && here && scan_decide && elapsed==127 && !waited) begin
    waited<=1;
    $display("wait %0d %0d",cycles,elapsed);
  end
  if (rebased_once && here && w_fire) $display("fire %0d %0d",cycles,elapsed);
  if (returned && here && (send_q4 || send_q6)) begin
    $display("resend %0d %0d",cycles,epoch_tick);
    $finish;
  end
end
endmodule

module tb;
  reg clk_net=0;
  arty_top_core_client dut(clk_net);
  always #5 clk_net=~clk_net;
  initial #8500 $finish;
endmodule
