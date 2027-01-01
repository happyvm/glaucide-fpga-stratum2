// SPDX-License-Identifier: Apache-2.0
// Count only TX edges strictly following the SYS stamp handshake.
// Saturation also represents an empty history after reset.
reg [4:0] age = 20;
reg previous = 0;
always @(posedge clk) begin
    if (rst) begin
        age <= 20;
        previous <= 0;
    end else if (f_w && send) begin
        age <= 0;
        previous <= 1;
    end else if (f_r && age < 20)
        age <= age + 1'b1;

    assert (!steps[0] || age >= 1);
    assert (!free || age >= 2);
    assert (!unres || age >= 3);
    assert (!unres || armed || win == 0);
    assert (!unres || !sfd_seen || age >= 4);
    assert (!armed || age >= 5'd4 + win);
    assert (!(|steps[8:2]) || age >= 20);
    assert (!pend || age >= 20);
    cover (!rst && previous && f_w && send);
    cover (!rst && previous && age == 19 && resolved && f_r);
end
endmodule
