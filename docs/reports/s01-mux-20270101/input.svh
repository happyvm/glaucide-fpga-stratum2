// SPDX-License-Identifier: Apache-2.0
module drain(input clk_net, rst_net, i6p_tx_valid, i6m_tx_valid,
    i6m_rx_ready, i6p_rx_ready, ndres_rx_ready,
    input [37:0] i6p_tx_data, input [281:0] i6m_compact_tx_data);
wire ndres_tx_valid=0;
wire [127:0] ndres_tx_data=0, ndres_rx_data;
wire ndres_tx_ready, ndres_rx_valid;
wire i6m_tx_ready, i6m_rx_valid, i6p_tx_ready, i6p_rx_valid;
wire [281:0] i6m_compact_rx_data;
wire [416:0] i6m_rx_data;
wire [37:0] i6p_rx_data;
@INPUTS@
reg held_m=0,held_p=0;
reg [416:0] old_m=0;
reg [37:0] old_p=0;
always @(posedge clk_net) begin
    if (rst_net) begin
        held_m<=0;
        held_p<=0;
    end else begin
        assert (ndres_tx_ready && !ndres_rx_valid);
        if (held_m) assert (i6m_rx_valid && i6m_rx_data==old_m);
        if (held_p) assert (i6p_rx_valid && i6p_rx_data==old_p);
        held_m<=i6m_rx_valid && !i6m_rx_ready;
        held_p<=i6p_rx_valid && !i6p_rx_ready;
        old_m<=i6m_rx_data;
        old_p<=i6p_rx_data;
        cover (held_m && held_p);
        cover (held_m && i6m_rx_ready);
    end
end
endmodule
