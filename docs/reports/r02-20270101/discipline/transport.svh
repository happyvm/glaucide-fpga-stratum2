// SPDX-License-Identifier: Apache-2.0
(* anyconst *) reg skew;
reg [1:0] phase=0;
wire clk_sync=(phase==0);
wire clk_net=(phase[0]==skew);
wire rst_sync=0, rst_net=0, rst=0;
reg [3:0] low=0;
always @(posedge tick) begin
    phase<=phase+1;
    if (clk_sync) low<=s ? 0 : (low<12 ? low+1 : 12);
    if (clk_net && low==12) assert(!sy);
    cover (clk_net && low==12 && !sy && skew);
    cover (clk_net && low==12 && !sy && !skew);
end
endmodule
