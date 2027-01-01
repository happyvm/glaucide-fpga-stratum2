// SPDX-License-Identifier: Apache-2.0
// Observe the origin of a positive NET status for any chosen tag.
// Independent clock enables allow either consumer to miss many epochs.
(* anyseq *) reg clk_sync, clk_net;
wire rst_sync=0, rst_net=0, rst=0;
(* anyconst *) reg [15:0] watched;
reg [47:0] history=0;
reg positive=0;
reg [15:0] previous=0;
reg changed=0;
always @(posedge tick) begin
    if (clk_sync) begin
        history<={history[31:0],time_rw[15:0]};
        if (s && history[47:32]==watched) positive<=1;
    end
    assert(send_epochs==history);
    assert(e_tx_data[216:200]=={history[47:32],s});
    assert(positive || e_rx_data[216:200]!={watched,1'b1});
    assert(positive || g_rx_data[216:200]!={watched,1'b1});
    assert(positive || held!={watched,1'b1});
    assert(!sy || (!net_time[15] && held=={net_time[15:0],1'b1}));
    assert(!sy || net_time[15:0]!=watched || positive);
    if (clk_net) begin
        changed<=previous!=net_time[15:0];
        previous<=net_time[15:0];
        cover(sy && net_time[15:0]==watched && watched==2);
        cover(changed && previous==1 && net_time[15:0]==2 && held==1 && !sy);
    end
end
endmodule
