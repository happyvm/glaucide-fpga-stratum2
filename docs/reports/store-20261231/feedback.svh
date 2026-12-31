// SPDX-License-Identifier: Apache-2.0
// From the last of SFD and final-word acceptance to permission for another frame.
wire [8:0] steps = {t_ok^ok1, ok1^ok2, ok2^ok3, t_bad^bd1, bd1^bd2, bd2^bd3,
                    pend, ack^ak1, ak1^ak2};
wire [4:0] remaining = armed ? 22-win :
                       steps[8] ? 6 : steps[7] ? 5 : steps[6] ? 4 :
                       steps[5] ? 5 : steps[4] ? 4 : steps[3] ? 3 :
                       pend ? 3 : steps[1] ? 2 : steps[0] ? 1 : 0;
wire progress = (armed || steps[1:0]!=0) ? f_r : (f_w && (!pend || stamps_ready));
reg checking = 0;
reg [4:0] prediction = 0;
reg done = 0;
always @(posedge clk) begin
    assume (rst == rst_tx);
    if (rst) assume (f_w && f_r);
    // The downstream unpack/MAC induction discharges this for committed frames.
    assume (!underrun);
    assert ((steps & (steps-1'b1)) == 0);
    assert ((steps != 0) == (par_w != ak2));
    assert (!unres || steps == 0);
    assert (busy == (unres && !sent_last));
    assert (free == (!unres && !steps));
    assert (!armed || (remaining>=7 && remaining<=22));
    assert (remaining!=0 || free || (unres && !armed));
    assert (!checking || remaining==prediction);
    assert (!done || free);
    checking <= !rst && remaining!=0;
    done <= !rst && remaining==1 && f_r;
    prediction <= remaining - progress - (f_r && bad);
    cover (!rst && armed && remaining==22);
    cover (!rst && f_r && bad);
    cover (!rst && pend && f_w && !stamps_ready);
    cover (done && start && f_r);
end
endmodule
