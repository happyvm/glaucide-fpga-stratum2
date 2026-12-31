// SPDX-License-Identifier: Apache-2.0
// Observe the first open edge of an eligible request, including simultaneous
// grants and retirements. No fairness assumption is added to the route proof.
localparam integer LIMIT = @LIMIT@, GAP = @GAP@;
reg watching = 0;
reg [13:0] age = 0, silent = 0;
wire start_window = eligible && !accept && !reserve && next_debt <= LIMIT;
wire late_finish = !finished && silent == GAP - 1;
always @(posedge clk_net) begin
  if (rst_net) begin
    watching <= 0;
    age <= 0;
    silent <= 0;
  end else begin
    if (watching) begin
      assert (waiting == age + 1);
      assert (age <= LIMIT * GAP);
      assert (silent < GAP && debt <= LIMIT);
      assert (age + debt * GAP <= LIMIT * GAP + silent);
      assert (age + (debt != 0 ? GAP - silent : 0) <= LIMIT * GAP);
      assert (reserve && !competing);
      assert (!eligible || (accept == !debt));
      assert (age < LIMIT * GAP || !eligible || accept);
      assert (!start_window);
    end
    if (start_window) begin
      watching <= 1;
      age <= 0;
      silent <= 0;
    end else if (watching) begin
      watching <= eligible && !accept && !late_finish;
      age <= age + 1;
      silent <= finished ? 0 : silent + 1;
    end
    cover (watching && age == LIMIT * GAP && accept);
    cover (watching && eligible && debt && late_finish);
    cover (watching && !eligible && debt);
  end
end
