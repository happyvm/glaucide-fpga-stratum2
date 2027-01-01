// SPDX-License-Identifier: Apache-2.0
// Count requests still upstream of the Ethernet arbiter. The IP emitter
// forwards a descriptor in the same cycle in which it takes the request.
wire [2:0] requests = 3'd0 + a@Fr_rx_valid + !a@Fr_tx_ready;
wire [2:0] heads = 3'd0 + h@H_rx_valid + !h@H_tx_ready;
wire [2:0] depth = requests + heads;
wire opportunity = !arb@F_st && a@Fr_tx_ready;
reg [3:0] expected_depth=0;
reg held_head=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        expected_depth<=0;
        held_head<=0;
    end else begin
        assert (depth==expected_depth && depth<=4);
        expected_depth<=depth + a@Fr_tx_valid - start_lane;
        assert (!held_head || h@H_rx_valid);
        held_head<=h@H_rx_valid && !start_lane;
        assert (!a@Fr_tx_valid || opportunity);
        assert (!ut@Fr_tx_valid || ut@Fr_tx_ready);
        assert (!ut@Fr_rx_ready || a@Fr_tx_valid);
        assert (!h@H_tx_valid || (h@H_tx_ready && a@Fr_rx_valid));
        assert (h@H_tx_valid==a@Fr_rx_ready);
        if (!selected && !h@H_rx_valid && (!opportunity || depth!=0))
            assert (h@H_tx_valid);
        cover (!selected && !h@H_rx_valid && !opportunity && h@H_tx_valid);
        cover (selected && !opportunity && !p@H_rx_valid);
    end
end
endmodule
