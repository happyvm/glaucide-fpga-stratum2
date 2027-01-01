// SPDX-License-Identifier: Apache-2.0
// A stalled echo request or a solicitation for target 2. Guided cover only.
(* anyconst *) reg ndp_case;
reg [5:0] step=0;
always @(posedge clk_net) begin
    step<=step+1;
    assume (!rst_net && !resolve_valid && local_ll==2);
    assume (meta_valid==(ndp_case ? step==0 : step<2));
    assume (meta_data=={128'd1,128'd2,8'd58,16'd24,8'd255,129'd0});
    assume (payload_valid==(ndp_case ? step<=5 : step<2));
    assume (payload_data==(!ndp_case ? {32'h80000000,6'h3c} :
        step==0 ? {32'h870078a8,6'h3c} :
        step==5 ? {32'h00000002,6'h3e} : {32'd0,6'h3c}));
    assume (req_ready==(step!=0 && step!=10) && out_ready);
end
endmodule
