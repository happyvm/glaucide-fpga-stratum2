// SPDX-License-Identifier: Apache-2.0
// Scoreboard for distinct *slots* in the survivor scan. At CMBI record
// the age, leap vote, jitter and separation from the chosen peer.
reg [3:0] visited=0, accepted=0, recent=0, updated=0;
wire [3:0] members={sv3,sv2,sv1,sv0};
wire [3:0] counted=members & visited;
wire [2:0] tally={2'b0,counted[0]}+counted[1]+counted[2]+counted[3];
wire [63:0] gap=th_a-th_b;
wire [63:0] distance=gap[63] ? -gap : gap;
wire [63:0] elapsed4=now_r-t4i;
wire [31:0] last_age=now_r[63:32]-proof[31:0];
wire agree_peer=(proof[32] && last_age<=64 && distance<=34359738 &&
                 vote==0 && jit_a<=68719477);
wire scanning=s_cmbi || s_divw || s_cmbm;
wire finished=s_fphi || s_divn || s_divj || s_sqrt || (s_out && ok);
wire [3:0] before_slot=(4'b1<<ia)-1'b1;
always @(posedge clk_sync) begin
    if (rst_sync || s_sys2) begin
        visited <= 0;
        accepted <= 0;
        recent <= 0;
        updated <= 0;
    end else if (s_cmbi) begin
        visited[ia] <= 1;
        accepted[ia] <= agree_peer;
        recent[ia] <= elapsed4[63:41]==0;
        updated[ia] <= last_age<=1;
    end
    if (!rst_sync) begin
        if (s_cmbi) begin
            assert(visited==before_slot);
            assert(a==ia && b==sp && meta_peer==ia);
        end
        if (s_divw || s_cmbm) assert(visited==(before_slot | (4'b1<<ia)));
        if (finished) assert(visited==15);
        if (scanning || finished) begin
            assert(step_votes==tally);
            assert(step_veto==((counted & ~accepted)!=0));
            assert(oldest_veto==((counted & ~recent)!=0));
            assert(recent_member==((counted & updated)!=0));
        end
        if (selected_valid) begin
            assert(selected_data[542]==(selected_data[492] && n_en==4 &&
                tally>=3 && !(members & ~recent)));
            assert(selected_data[541]==(selected_data[492] && n_en==4 &&
                tally>=3 && !(members & ~accepted) && !(members & ~recent)));
            assert(selected_data[543]==(selected_data[541] && |(members & updated)));
            assert(!selected_data[542] || selected_data[540:509]==now_r[63:32]);
        end
    end
end
endmodule
