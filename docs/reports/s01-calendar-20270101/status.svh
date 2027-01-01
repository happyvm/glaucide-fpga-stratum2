// SPDX-License-Identifier: Apache-2.0
// Observe the guard bit as seen at each clock edge. An arbitrary change
// begins a new run. All other fields, including both epochs, are free.
(* anyconst *) reg skew;
reg [1:0] phase=0;
wire clk_sync=(phase==0);
wire clk_net=(phase[0]==skew);
wire rst_sync=0, rst_net=0, rst=0;
reg bit_seen=0;
reg [3:0] age=0;
always @(posedge tick) begin
    phase<=phase+1;
    if (clk_sync) begin
        bit_seen<=slow_st[5];
        age<=bit_seen!=slow_st[5] ? 1 : (age<12 ? age+1 : 12);
    end
    if (clk_net && age==12)
        assert (st[5]==bit_seen);
    cover (clk_net && age==12 && st[5] && skew);
    cover (clk_net && age==12 && st[5] && !skew);
    cover (clk_net && age==12 && !st[5]);
end
endmodule
