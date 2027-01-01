// SPDX-License-Identifier: Apache-2.0
// Observe the same-edge pattern. No assumption on future inputs.
reg matching = 0;
reg [13:0] phase = 0;
wire seed = eligible && !reserve && !competing && !finished && debt==1;
wire same_edge = arp && competing==1 && finished;
wire matched = eligible && (phase==0 ? same_edge : (!competing && !finished));
reg early_return = 0;
always @(posedge clk_net) begin
  if (rst_net) begin
    matching <= 0;
    phase <= 0;
    early_return <= 0;
  end else begin
    if (matching) begin
      assert (debt==1);
      assert (!serving);
      assert (waiting==phase);
      assert (reserve==(phase!=0));
      assert (!accept);
      if (matched) assert (next_debt==1);
    end
    if (early_return) begin
      assert (reserve && debt==0);
      assert (!eligible || accept);
    end
    early_return <= eligible && waiting!=0 && waiting<16383 && debt==1 && finished;
    matching <= seed || (matching && matched);
    phase <= seed ? 14'd1 : phase+1'b1;
    cover (matching && phase==3 && matched);
    cover (early_return && accept);
  end
end
