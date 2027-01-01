// SPDX-License-Identifier: Apache-2.0
// Local at the decision edge. Backpressure and frozen headers are independent.
reg check_normal=0, check_kod=0, saved=0;
reg check_old=0;
reg [15:0] header;
always @(posedge clk_net) begin
    check_normal <= !rst_net && done && go_n && !synced;
    check_old <= !rst_net && take_m && wrong_epoch;
    check_kod <= !rst_net && done && go_k;
    saved <= !rst_net && !done && !send_o;
    header <= ra[127:112];
    if (!rst_net) begin
        assert(synced || (!xl_reply && !save_ctx));
        assert(synced || !go_n || (n_ra[127:126]==3 && n_ra[119:112]==16));
        assert(!check_normal || (ra[127:126]==3 && ra[119:112]==16));
        assert(!check_kod || (ra[127:126]==3 && ra[119:112]==0));
        assert(!saved || ra[127:112]==header);
        assert(!check_old || rx_stale);
    end
end
endmodule
