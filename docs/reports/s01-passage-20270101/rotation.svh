// SPDX-License-Identifier: Apache-2.0
// Count bypasses from continuous eligibility. There is no fourth producer.
wire [2:0] offered={h2_valid,h1_valid,q0};
wire [2:0] accepted={h2_ready,h1_ready,h0_ready};
wire free_slot=!st && hdr_ready;
always @(posedge clk_net) if (!rst_net) begin
    assume (!h3_valid);
    assert (hdr_valid==(free_slot && |offered));
    assert (!h3_ready);
    assert (hdr_valid==(|accepted));
    assert ($onehot0(accepted));
end
generate for (genvar n=0;n<3;n=n+1) begin: lanes
    reg [1:0] bypass=0;
    always @(posedge clk_net) begin
        if (rst_net || !offered[n] || accepted[n]) bypass<=0;
        else if (free_slot) bypass<=bypass+1;
        if (!rst_net) begin
            assert (bypass<=2);
            assert (rr<3);
            if (bypass!=0) assert (rr!=n);
            if (bypass==2) assert (rr==(n+2)%3);
            if (offered[n] && free_slot && bypass==2) assert (accepted[n]);
            cover (accepted[n] && bypass==2);
        end
    end
end endgenerate
endmodule
