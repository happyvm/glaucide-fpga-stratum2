// SPDX-License-Identifier: Apache-2.0
// Half-SYS product time. A NET edge either coincides with SYS or lies
// strictly between two SYS edges. Only the order matters for this FIFO.
(* anyconst *) reg skew;
reg [1:0] phase = 0;
reg [4:0] clear_age = 24;
wire [2:0] weight = phase==0 ? 2 : phase==1 ? (skew ? 5 : 1) : phase==2 ? 0 : 3;
wire [7:0] pressure = 4*used + weight;
always @(posedge clk) begin
    if (rst) begin
        phase<=0;
        clear_age<=24;
    end else begin
        assume (f_r==!phase[0]);
        assume (f_w==(phase==skew));
        phase<=phase+1;
        if (f_r && !out_ready) clear_age<=0;
        else if (clear_age<24) clear_age<=clear_age+1;
        cover (full && skew);
        cover (full && !skew);
    end
    assert (writes-w1<=5'd1);
    assert (writes-w2<=5'd2);
    assert (reads-r1<=5'd2);
    assert (reads-r2<=5'd4);
    assert (clear_age<=24);
    assert (pressure<=69-clear_age);
    assert (!full || clear_age<24);
end
endmodule
