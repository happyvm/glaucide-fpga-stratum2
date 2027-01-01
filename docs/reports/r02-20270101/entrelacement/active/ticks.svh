// SPDX-License-Identifier: Apache-2.0
// Free clock enables. Count only edges sampled by NET, even when tick stays high.
wire [2:0] debt = {2'd0,phase ^ sample} + {2'd0,sample ^ stable}
                + {2'd0,stable ^ prior};
wire observed = do_net && tick;
reg valid = 0;
reg [2:0] available = 0;
reg [18:0] expected = 0;
reg [4:0] history = 0;
always @(posedge step) begin
    valid <= !rst_net && !rst_tx;
    if (valid) begin
        assert (debt <= available);
        assert (progress == expected);
    end
    assert (debt <= 3);
    assert (!observed || debt != 0);
    assert ((do_net && tx_period) == (observed && progress == 19'h7ffff));
    available <= debt + do_tx - observed;
    expected <= progress + observed;
    history <= (rst_net || rst_tx) ? 0 : {history[3:0],do_tx};
    if (valid) begin
        cover (history == 5'b10101 && observed);
        cover (debt == 3 && !do_tx && observed);
        cover (history == 0 && do_net && do_tx && !observed);
    end
end
endmodule
