// SPDX-License-Identifier: Apache-2.0
// Accelerated witness. All four stale next hops are due before the first
// acceptance. Earlier slots become due again as later slots await service.
module rotation(input clk_net);
  localparam [125:0] IP = (128'hfe80_0000_0000_0000_0000_0000_0000_0040 >> 2);
  localparam [45:0] MAC = (48'h0200_0000_0040 >> 2);
  reg [6:0] step = 0;
  reg [3:0] accepted = 0;
  reg [3:0] sent = 0;
  reg ack = 0;
  reg [1:0] tx_delay = 0;
  reg ordered = 1;
  wire [1:0] addr = step[1:0];
  wire [1:0] selected = step[2:1] - 2;
  wire [127:0] target;
  wire [47:0] destination;
  wire valid;
  wire accept = valid && step >= 16 && !tx_delay;
  wire sfd = tx_delay == 1;
  arty_top_core_nbr dut (
    .rst(1'b0), .rst_net(1'b0), .clk_net(clk_net), .flush(1'b0),
    .learn_data({IP,addr,MAC,addr,6'b100011}), .learn_valid(step < 4),
    .lookup_data({IP,selected}), .lookup_valid(step >= 4 && step < 12 && !step[0]),
    .rsp_ready(1'b1), .nd_used(step >= 5 && step < 12 && step[0]),
    .nud_status({1'b1,sfd,ack}), .nud_valid(valid), .nud_ip(target), .nud_mac(destination)
  );
  always @(posedge clk_net) begin
    step <= step + 1'b1;
    ack <= accept;
    if (accept) begin
      tx_delay <= 3;
      accepted <= accepted + 1'b1;
      ordered <= ordered && {target,destination} == {IP,accepted[1:0],MAC,accepted[1:0]};
    end else if (tx_delay != 0) tx_delay <= tx_delay - 1'b1;
    if (sfd) sent <= sent + 1'b1;
    cover (ordered && accepted == 4 && sent == 4);
    cover (ordered && accepted == 12 && sent == 12);
  end
endmodule
