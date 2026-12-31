// SPDX-License-Identifier: Apache-2.0
// Receiver-side abstraction. Model arrivals after sampling at clk_net.
// The producer holds each word through three destination clock edges.
module ring_formal(input clk);
  reg [1:0] startup = 0;
  always @(posedge clk) if (startup != 3) startup <= startup + 1;
  wire rst = startup < 2;
  (* anyseq *) wire offer;
  (* anyseq *) wire [32:0] word;
  reg toggle = 0;
  reg [32:0] held = 0;
  // Independent reference pipeline, without the held-data optimization.
  reg [32:0] stage1 = 0, stage2 = 0, expected = 0;
  reg [2:0] flight = 0;
  wire launch = !rst && offer && !(|flight[1:0]);
  always @(posedge clk) begin
    stage1 <= word;
    stage2 <= stage1;
    expected <= stage2;
    flight <= {flight[1:0], launch};
    if (launch) begin
      held <= word;
      toggle <= !toggle;
    end
  end
  wire [575:0] snap;
  arty_debug_sfd_ring ring(clk, rst, toggle, held, snap);
  wire [31:0] seq = snap[575:544], invalid = snap[543:512];
  wire accept = flight[2] && expected[32];
  wire reject = flight[2] && !expected[32];
  always @(posedge clk) begin
    if (startup == 2) assert(snap == 0);
    if (startup == 3) begin
      // Strengthen induction with the data invariant for every occupied stage.
      if (flight[0]) assert(stage1 == held);
      if (flight[1]) assert(stage2 == held);
      if (flight[2]) assert(expected == held);
      assert(seq == $past(seq) + $past(accept));
      assert(invalid == $past(invalid) + $past(reject));
      cover(seq == 2 && invalid == 1);
    end
  end
  genvar i;
  generate for (i=0; i<16; i=i+1) begin: check_slot
    wire [31:0] slot = snap[511 - 32*i -: 32];
    always @(posedge clk) if (startup == 3) begin
      if ($past(accept && seq[3:0] == i)) assert(slot == $past(expected[31:0]));
      else assert(slot == $past(slot));
    end
  end endgenerate
endmodule
