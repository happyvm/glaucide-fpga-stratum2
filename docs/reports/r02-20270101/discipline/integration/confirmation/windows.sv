// SPDX-License-Identifier: Apache-2.0
module windows(input clk, input [31:0] first, second, old_reply, new_reply);
wire [31:0] dt=second-first;
wire [31:0] gap=new_reply-old_reply;
always @(posedge clk)
    if (dt>=66 && dt<=192 && first-old_reply<=64 && second-new_reply<=64)
        assert(gap>=2 && gap<=256);
endmodule
