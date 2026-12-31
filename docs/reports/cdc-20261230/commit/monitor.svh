// SPDX-License-Identifier: Apache-2.0
// Normal service starting from the declared initial state. The independent
// reset proof and the board tests cover entry into this interval.
always @* assume (!rst && !rst_tx);

wire [4:0] flight = {hreq ^ hq1, hq1 ^ hq2, hq2 ^ hq3, hq3 ^ ha1, ha1 ^ ha2};
reg issued = 0, received = 0;
reg [10:0] launch = 0, delivered = 0;

always @(posedge clk) begin
    if (offer) begin
        assert (flight == 0 && issued == received);
        launch <= cptr;
        issued <= !issued;
    end
end

reg tx_past = 0;
always @(posedge clk_tx) begin
    if (hq_e) begin
        assert (issued != received && cx == launch);
        delivered <= launch;
        received <= !received;
    end
    tx_past <= 1;
    if (tx_past) begin
        assert (rptr == $past(rptr) + {10'd0, $past(snd)});
        assert ($past(snd) ? $onehot(rgray ^ $past(rgray)) : rgray == $past(rgray));
    end
end

always @($global_clock) begin
    assert ($onehot0(flight));
    assert (hreq == issued && hq3 == received);
    assert (cx == launch && cpt == delivered);
    if (issued == received) assert (cx == cpt);
    assert (rgray == (rptr ^ (rptr >> 1)));
    assert (offer == ((ha2 == hreq) && (cptr != cx)));
    assert (hq_e == (hq2 != hq3));
    cover (issued && !received && cx == 11'h7ff && cptr != cx);
    cover (!issued && !received && flight == 0 && cpt != 0);
end
endmodule
