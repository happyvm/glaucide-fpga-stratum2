// SPDX-License-Identifier: Apache-2.0
module drain(input clk, rst, offer, mute, input [37:0] word);
    wire [37:0] wh, wt;
    wire [9:0] single, bh, bt;
    wire push_ready, present, pop, second_w, send, room, valid, take, second_b;
    wire [2:0] left, stage;
    wire [4:0] count;
    wire [10:0] length;
    wire sfd, drop, final_w, final_b, fault, under;
    reg [11:0] prefix = 0;
`ifdef FAULT
    reg [6:0] tick = 0;
    always @(posedge clk) begin
        tick <= tick+1;
        assume (!rst && offer == (tick == 24) && word == 38'h3e);
    end
`endif
    wire open = prefix != 0;
    wire enter = (open || offer) && push_ready;
    arty_top_txhdl_chan #(.W(38)) words(.clk(clk),.rst(rst),
        .tx_data(word),.tx_valid(enter),.tx_ready(push_ready),
        .rx_data(wh),.rx_valid(present),.rx_ready(pop),.second(wt),.second_v(second_w));
    arty_top_core_tx_path_unpack unpack(.clk_tx(clk),.rst_tx(rst),.rst(rst),
        .inp_data(wh),.inp_valid(present),.inp_ready(pop),
        .out_data(single),.out_valid(send),.out_ready(room),.left(left),.final_w(final_w),.drop(drop));
    arty_top_txhdl_chan #(.W(10)) bytes_q(.clk(clk),.rst(rst),
        .tx_data(single),.tx_valid(send),.tx_ready(room),
        .rx_data(bh),.rx_valid(valid),.rx_ready(take),.second(bt),.second_v(second_b));
    arty_top_mii_tx mac(.clk_tx(clk),.rst_tx(rst),.rst(rst),.mute(mute),
        .frames_data(bh),.frames_valid(valid),.frames_ready(take),.underrun(under),.sfd(sfd),
        .stage(stage),.count(count),.length(length),.final_b(final_b),.fault(fault));
    function automatic [2:0] size(input [37:0] w);
        size = w[5:2]==8 ? 1 : w[5:2]==12 ? 2 : w[5:2]==14 ? 3 : 4;
    endfunction
    function automatic legal(input [37:0] w);
        legal = !w[0] && (w[5:2]==15 || (w[1] && (w[5:2]==8 || w[5:2]==12 || w[5:2]==14)));
    endfunction
    wire idle = stage == 0;
    wire unfinished = !idle && !final_b;
    wire [11:0] a = unfinished ? length : 0;
    wire [11:0] b = valid ? (bh[1] ? 0 : a+1) : a;
    wire [11:0] c = second_b ? (bt[1] ? 0 : b+1) : b;
    wire [11:0] d = left ? (final_w ? 0 : c+left) : c;
    wire [11:0] e = present ? (wh[1] ? 0 : d+size(wh)) : d;
    wire [11:0] f = second_w ? (wt[1] ? 0 : e+size(wt)) : e;
    wire [5:0] mac_cost = idle ? count :
        (stage==1 ? 18-count : stage==2 ? 1 : 0) + (final_b ? 24 : 0);
    wire [1:0] fetch = valid ? 0 : left ? 1 : present ? 2 : 0;
    wire [4:0] octets = (present ? size(wh) : 0) + (second_w ? size(wt) : 0) +
                         left + valid + second_b;
    wire [3:0] ends = (present && wh[1]) + (second_w && wt[1]) +
                      (left!=0 && final_w) + (valid && bh[1]) + (second_b && bt[1]);
    wire [3:0] starts = ends + open - unfinished;
    wire [9:0] debt = (mac_cost < fetch ? fetch : mac_cost) + 2*octets + 24*ends + 16*starts;
    wire [9:0] cost = 2*size(word) + (word[1] ? 24 : 0) + (!open ? 18 : 0);
    reg [9:0] ceiling;
    reg [3:0] pending_sfd = 0;
    reg follow = 0;
    always @(posedge clk) begin
        follow <= !rst;
        pending_sfd <= rst ? 0 : pending_sfd + (enter && !open) - sfd;
        ceiling <= debt - (debt != 0) + (enter ? cost : 0);
        if (rst) prefix <= 0;
        else begin
            if (enter) begin
                assume (legal(word));
`ifdef ETHERNET
                assume (!word[1] || prefix+size(word) >= 64);
`endif
                assume (prefix+size(word) <= 1518);
                assume (word[1] || prefix+size(word) < 1518);
                prefix <= word[1] ? 0 : prefix+size(word);
            end
            assert (!second_w || present);
            assert (!second_b || valid);
            assert (!present || legal(wh));
            assert (!second_w || legal(wt));
            assert (left<=4 && (!valid || !bh[0]) && (!second_b || !bt[0]));
            assert (!drop && (!send || !single[0]));
            assert (stage <= 3 && !fault && !under);
            assert (!idle || count <= 23);
            if (stage==1) assert (count>=1 && count<=16);
            if (!idle) assert (length>=1 && length<=1518);
            assert (a < 1518 && b < 1518 && c < 1518 && d < 1518 && e < 1518);
            assert (prefix==f && prefix<1518);
            if (left) assert (c+left<=1518);
            if (present) assert (d+size(wh)<=1518);
            if (second_w) assert (e+size(wt)<=1518);
            assert (!unfinished || (stage!=3 || valid));
            assert (starts<=5);
            assert (pending_sfd == starts + (stage==1 && count<=15));
            assert (!sfd || pending_sfd!=0);
            assert (debt!=0 || !pending_sfd);
            assert (!follow || debt<=ceiling);
            assert (debt!=0 || (!open && !present && !valid && !left && idle && !count));
            assert (debt<=270);
`ifdef ETHERNET
            if (!idle && final_b) assert (length >= 64);
            if (valid && bh[1]) assert (a+1>=64);
            if (second_b && bt[1]) assert (b+1>=64);
            if (left && final_w) assert (c+left>=64);
            if (present && wh[1]) assert (d+size(wh)>=64);
            if (second_w && wt[1]) assert (e+size(wt)>=64);
            assert (starts <= 1 && ends <= 1 && debt <= 88);
`endif
            cover (second_w && second_b && left==4);
            cover (debt == 0 && enter && !open);
            cover (stage == 3 && !final_b && take && bh[1]);
            cover (stage == 1 && count == 15 && mute);
        end
    end
endmodule
