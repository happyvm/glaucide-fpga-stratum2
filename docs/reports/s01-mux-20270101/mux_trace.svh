// SPDX-License-Identifier: Apache-2.0
// Guided reachability only. One valid eight-byte UDP datagram to a closed
// port. Compete at its grant, precede the error, or offer the error alone.
(* anyconst *) reg [1:0] scenario;
reg [5:0] step=0;
always @(posedge clk_net) begin
    step<=step+1;
    assume (!rst_net);
    assume (meta_valid==(step<2));
    assume (meta_data=={128'd1,128'd2,8'd17,16'd8,208'd0});
    assume (data_valid==(step==1 || step==2));
    assume (data_data==(step==1 ? {32'h00010002,6'h3c} : {32'h0008ffd8,6'h3e}));
    assume (control_meta_valid==((scenario==0 && step>=3 && step<=19) ||
                                (scenario==1 && step==2)));
    assume (control_data_valid==(scenario==1 && (step==3 || step==4)));
    assume (control_data_data=={32'd0,4'hf,step==4,1'b0});
    assume (icmp_meta_ready && icmp_data_ready==(step!=5));
end
endmodule
