// SPDX-License-Identifier: Apache-2.0
// Abstract any UDP producer with at least three words per datagram.
// A ghost bit follows one arbitrary request in the two descriptor FIFOs.
module passages(input clk, input reset, input offer, input select_one,
                input payload, input end_word, input other, input control,
                input last_control, input mask, input down, input accept);
    reg [1:0] phase = 0;
    reg chosen = 0, pending = 0;
    reg [2:0] earlier = 0;
    wire ready, queued, grant, space, pv, pop, issued, room, visible;
    wire [UW-1:0] q;
    wire [AW-1:0] a;
    wire [37:0] p;
    wire issue = offer && phase == 0;
    wire mark = issue && !chosen && select_one;
    wire beat = phase != 0 && payload && space;
    wire final_word = phase == 3 && end_word;
    wire take = visible && accept;
    wire qtoken, atoken;
    arty_top_txhdl_chan #(.W(UW)) ut_r(clk, reset, {{(UW-1){1'b0}},mark}, issue && ready,
        ready, q, queued, grant, qtoken);
    arty_top_txhdl_chan #(.W(38)) ut_p(clk, reset, {36'd0,final_word,1'b0}, beat, space,
        p, pv, pop, );
    arty_top_core_arbFAMILY ip_arb(.clk_net(clk),.rst_net(reset),.rst(1'b0),
        .r0_valid(other),.p0_valid(control),.p0_data({36'd0,last_control,1'b0}),.reserve(mask),
        .r1_valid(queued),.r1_ready(grant),.p1_data(p),.p1_valid(pv),.p1_ready(pop),
        .req_valid(issued),.req_ready(room),.payload_ready(down));
    arty_top_txhdl_chan #(.W(AW)) a_r(clk, reset, {{(AW-1){1'b0}},grant && q[0]},
        issued, room, a, visible, take, atoken);
    always @(posedge clk) begin
        if (reset) begin
            phase <= 0;
            chosen <= 0;
            pending <= 0;
            earlier <= 0;
        end else begin
            if (issue) begin
                assert (ready && !queued);
                phase <= 1;
            end
            if (beat) phase <= final_word ? 0 : (phase == 3 ? 3 : phase+1);
            if (mark) begin
                chosen <= 1;
                pending <= 1;
            end
            assert (pending == (qtoken || atoken));
            assert (!(qtoken && atoken));
            if ((mark || pending) && take) begin
                if (a[0]) begin
                    assert (pending);
                    pending <= 0;
                end else begin
                    assert (earlier < 3);
                    earlier <= earlier + 1;
                end
            end
            cover (mark && !room);
            cover (mark && issued);
            cover (take && a[0] && earlier == 0);
            cover (take && a[0] && earlier == 3);
        end
    end
endmodule
