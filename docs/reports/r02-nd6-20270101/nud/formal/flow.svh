// SPDX-License-Identifier: Apache-2.0
// Accelerated witnesses only. Delay and probe clocks count four and
// three cycles respectively. The controller still waits for each SFD.
module flow(input clk_net);
  localparam [127:0] IP = 128'hfe80_0000_0000_0000_0000_0000_0000_0042;
  localparam [47:0] MAC = 48'h0200_0000_0042;
  (* anyconst *) reg [2:0] scenario;
  reg [5:0] step = 0;
  reg [2:0] departures = 0;
  reg [2:0] offers = 0;
  wire [49:0] rsp;
  wire [127:0] target;
  wire [47:0] destination;
  wire valid, rsp_valid;
  wire learn = step == 0;
  wire early = scenario == 1 && step == 11;
  wire during = scenario == 2 && step == 12;
  wire delayed = scenario == 3 && step == 17;
  wire final_na = scenario == 4 && step == 31;
  wire repeat_na = scenario == 5 && step == 16;
  wire change_ns = scenario == 6 && step == 17;
  wire replace = scenario == 7 && step == 9;
  wire update_na = early || during || delayed || final_na || repeat_na || replace;
  wire [47:0] mac = (replace || change_ns) ? MAC + 1'b1 : MAC;
  wire [181:0] command = {IP,mac,learn || repeat_na || change_ns,1'b0,!learn,change_ns,
                          !change_ns,learn || repeat_na || change_ns || replace || during};
  reg ack = 0;
  reg [2:0] tx_delay = 0;
  wire accept = valid && step >= 8 && !ack && !tx_delay;
  wire sfd = tx_delay == 1;
  wire idle = step < 27 || step >= 31;
  arty_top_core_nbr dut (
    .rst(1'b0), .rst_net(1'b0), .clk_net(clk_net), .flush(1'b0),
    .learn_data(command), .learn_valid(learn || update_na || change_ns),
    .lookup_data(IP), .lookup_valid(step == 2 || step == 32),
    .rsp_ready(1'b1), .rsp_valid(rsp_valid), .rsp_data(rsp),
    .nd_used(step == 4), .nud_status({idle,sfd,ack}),
    .nud_valid(valid), .nud_ip(target), .nud_mac(destination)
  );
  always @(posedge clk_net) begin
    step <= step + 1'b1;
    ack <= accept;
    if (accept) begin
      tx_delay <= 4;
      offers <= offers + 1'b1;
    end else if (tx_delay != 0) tx_delay <= tx_delay - 1'b1;
    if (sfd) departures <= departures + 1'b1;
    if (step == 32 && rsp_valid && offers == departures) begin
      cover (scenario == 0 && departures == 3 && !rsp[49]);
      cover (scenario == 1 && departures == 1 && rsp == {1'b1,MAC,1'b0});
      cover (scenario == 2 && departures == 1 && rsp == {1'b1,MAC,1'b0});
      cover (scenario == 3 && departures == 2 && rsp == {1'b1,MAC,1'b0});
      cover (scenario == 4 && departures == 3 && rsp == {1'b1,MAC,1'b0});
      cover (scenario == 5 && departures == 3 && !rsp[49]);
      cover (scenario == 6 && departures == 2 && rsp == {1'b1,MAC + 1'b1,1'b0});
      cover (scenario == 7 && departures == 1 && rsp == {1'b1,MAC + 1'b1,1'b0});
    end
  end
endmodule
