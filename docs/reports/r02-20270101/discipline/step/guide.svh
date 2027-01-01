// SPDX-License-Identifier: Apache-2.0
// Accelerate the clock between selected observations for cover only.
(* anyconst *) reg backward;
reg [6:0] tick=0;
wire [31:0] reading=tick<56 ? 1 : tick<59 ? 100 : tick<69 ? 180 : 200;
wire [15:0] generation=tick>=69 ? 16'd1 : 16'd0;
wire [63:0] delta=(tick==56 || tick==59) ?
    (backward ? 64'hffffffff00000000 : 64'h100000000) : 0;
always @(posedge clk_sync) begin
    tick <= tick+1;
    assume(!rst_sync && !leaps_valid && poll_log2==4);
    assume(sel_valid==(tick==0 || tick==56 || tick==59 || tick==70));
    assume(sel_data=={2'b11, reading, generation, 1'b1, 2'b0, delta,
                       362'b0, reading, 32'b0});
    assume(time_rw=={reading, 48'b0, generation});
end
endmodule
