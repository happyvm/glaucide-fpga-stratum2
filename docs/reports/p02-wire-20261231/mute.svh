// SPDX-License-Identifier: Apache-2.0
// Cancellation may be requested at any SYS edge. Retirement clears it,
// and the ACK crosses back before another frame may start.
wire [8:0] stages = {t_ok^ok1, ok1^ok2, ok2^ok3, t_bad^bd1, bd1^bd2,
                     bd2^bd3, pend, ack^ak1, ak1^ak2};
reg seen_mute = 0;
always @(posedge clk) begin
    assume (rst == rst_tx);
    if (rst) assume (f_w && f_r);
    if (rst || (f_r && (ok || bad))) seen_mute <= 0;
    else if (f_r && mute) seen_mute <= 1;
    assert ((stages & (stages-1'b1)) == 0);
    assert ((stages != 0) == (par_w != ak2));
    assert (!unres || stages == 0);
    assert (stages[2:1]!=0 || !cancel1 || expire);
    assert (stages[2:0]!=0 || !cancel2 || cancel1);
    assert (!seen_mute || mute);
    assert (!ok || (!seen_mute && !mute));
    if (!rst) begin
        cover (f_r && bad && seen_mute && !underrun);
        cover (f_r && ok);
    end
end
endmodule
