// SPDX-License-Identifier: Apache-2.0
    wire b_ready,b_send,b_event,b_mute;
    wire [37:0] b_data;
    wire [139:0] b_stamp;
    integer wc=0,rc=0,tags=0,collisions=0;
    arty_top_core_tx_path_store trial(.clk(clk),.rst(rst),.clk_tx(tx),.rst_tx(rst),
        .frames_data(din),.frames_valid(valid),.frames_ready(b_ready),.time_rw(now),
        .sfd(sfd),.underrun(1'b0),.stamps_valid(b_event),.stamps_ready(stamp_ready),
        .stamps_data(b_stamp),.mute(b_mute),
        .tx_frames_data(b_data),.tx_frames_valid(b_send),.tx_frames_ready(downstream));
    always @(posedge clk) if (!rst) begin
        wc=wc+1;
        if ({trial.lag_head,trial.target_head} !== {dut.lag_head,dut.target_head})
            $fatal(1,"TX queue data %d",wc);
        if ({b_ready,b_stamp,b_event} !== {ready,dut.stamps_data,event_out})
            $fatal(1,"write side %d",wc);
        if (event_out && dut.stamps_data[139]) tags=tags+1;
        if (dut.commit && dut.cookie_wr[5:0]==dut.cookie_rd[5:0]) collisions=collisions+1;
    end
    always @(posedge tx) if (!rst) begin
        rc=rc+1;
        if ({b_send,b_mute,b_data} !== {send,dut.mute,dout})
            $fatal(1,"TX side %d valid=%b",rc,send);
    end
    final $display("COUNTS %d %d %d %d",wc,rc,tags,collisions);
