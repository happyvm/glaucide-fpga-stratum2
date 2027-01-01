// SPDX-License-Identifier: Apache-2.0
// Local COVER witness only. A start-up step, PANIC in the new generation,
// then two small corrections. Keep the next event stable while stalled.
reg [5:0] updates=0;
always @(posedge clk_sync) begin
    assume(!rst_sync && !leaps_valid && poll_log2==4 && sel_valid);
    assume(sel_data[508:493]==(updates==0 ? 0 : 1));
    assume(sel_data[492] && sel_data[63:0]==updates);
    assume(sel_data[489:426]==(updates==0 ? (64'd1<<32) :
                                 updates==1 ? (64'd1001<<32) : 0));
    assume(sel_data[425:64]==0 && sel_data[491:490]==0);
    assume(time_rw==(updates==0 ? 0 : (96'd1<<64)|1));
    if (sel_ready) updates <= updates+1;
end
endmodule
