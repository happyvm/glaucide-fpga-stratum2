// SPDX-License-Identifier: Apache-2.0
module drain(input tick, input d);
(* anyconst *) reg skew;
reg [@BITS:0] phase=0;
wire clk=!phase[0];
wire slow=phase==skew;
wire [3:0] depth;
wire capacity;
wire [95:0] slow_time;
reg [20:0] history=0;
reg [3:0] age=0;
@MODULE path(.tick(tick),.clk(clk),.@SLOW(slow),.rst(1'b0),.@RESET(1'b0),
 .time_rw({95'b0,d}),.out_rw(slow_time),.depth(depth),.capacity(capacity));
always @(posedge tick) begin
   phase<=phase+1;
   if (clk) history<={history[19:0],d};
   if (slow && age<7) age<=age+1;
   assert (capacity);
   if (slow && age>=5) assert (depth==3);
   if (slow && age>=7) begin
       assert (slow_time[0]==(skew ? history[@LAG1] : history[@LAG0]));
       cover (slow_time[0] && skew);
       cover (slow_time[0] && !skew);
   end
end
endmodule
