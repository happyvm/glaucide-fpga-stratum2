// SPDX-License-Identifier: Apache-2.0
// Observe a persistent request from the first refused, unmasked edge.
// Time is counted in NET edges. The low 14 bits include the open edge.
// No assumption of prompt completions is added to the RTL.
localparam integer NEW = @MAX@, LAST = 26 - NEW;
localparam integer DEADLINE = (LAST+1)*16384-1;
reg watching = 0;
reg [18:0] elapsed_net = 0;
reg [7:0] completions = 0;
wire [4:0] round_index = elapsed_net[18:14];
wire launch_window = !watching && eligible && !reserve && !accept && next_debt <= 27 && competing <= NEW;
// The last drain edge observes earlier finishes, not a simultaneous one.
wire missed_window = waiting == 16383 && debt != 0 && completions <= NEW;
always @(posedge clk_net) begin
  if (rst_net) begin
    watching <= 0;
    elapsed_net <= 0;
    completions <= 0;
  end else if (launch_window) begin
    watching <= 1;
    elapsed_net <= 1;
    completions <= 0;
  end else if (watching) begin
    assert (!serving);
    assert (waiting == elapsed_net[13:0]);
    assert (round_index <= LAST);
    assert (competing <= 5);
    assert (debt + completions + {4'd0,round_index} <= 27);
    if (!waiting) begin
      assert (!completions);
      assert (debt + {4'd0,round_index} <= LAST + 1);
    end
    assert (elapsed_net <= DEADLINE);
    assert (elapsed_net != DEADLINE || !eligible || accept || missed_window);
    watching <= eligible && !accept && !missed_window && competing <= NEW;
    elapsed_net <= elapsed_net + 1'b1;
    completions <= !waiting || waiting == 16383 ? 0 : completions + finished;
    cover (eligible && completions == 3 && accept);
    cover (eligible && completions == 1 && debt && !finished);
    cover (!eligible && debt);
  end
end
