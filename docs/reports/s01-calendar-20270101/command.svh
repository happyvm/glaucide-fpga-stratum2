// SPDX-License-Identifier: Apache-2.0
module drain(input tick, input en, input [31:0] trm, input [95:0] ste);
(* anyconst *) reg skew;
reg [2:0] phase=0;
wire clk=!phase[0];
wire clk_sync=(phase==skew);
wire rst=0,rst_sync=0;
wire [31:0] trim;
wire [95:0] step;
wire step_en;
@PATH
reg [17:0] history=0;
always @(posedge tick) begin
   phase<=phase+1;
   history<={history[16:0],clk_sync && en};
   if (clk_sync) assert (commands_tx_ready);
   if (clk) begin
      assert (step_en==(skew ? history[16] : history[17]));
      assert (step_en || !step);
      cover (step_en && skew);
      cover (step_en && !skew);
   end
end
endmodule
