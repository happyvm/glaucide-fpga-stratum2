// SPDX-License-Identifier: Apache-2.0
// Local COVER only. Let the real 15-cycle startup finish. All four
// associations are enabled when the first time step arrives.
reg [5:0] f_ticks=0;
reg [3:0] visited=0;
always @(posedge clk_net) begin
    f_ticks<=f_ticks+1;
    visited <= visited | rebased_rows;
    cover(&visited && rebase_pending==0);
    assume(!rst_net && !meta_valid && up0_en && up1_en && up2_en && up3_en);
    assume(!up0_v6 && !up1_v6 && !up2_v6 && !up3_v6);
    assume(arp_lookup_ready && arp_rsp_valid==is_lwt && !arp_rsp_data[48]);
    assume(!stamp_present && poll_log2==4);
    assume(!tx_stamp && !tx_period && !rep_valid && !nd_rsp_valid);
    assume(!meta_data && !rep_data && !arp_rsp_data && !rnd);
    assume(up0_addr==1 && up1_addr==2 && up2_addr==3 && up3_addr==4);
    assume(time_rw==(f_ticks<16 ? 0 : 1));
end
endmodule
