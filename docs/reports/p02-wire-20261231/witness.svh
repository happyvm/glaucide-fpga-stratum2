// SPDX-License-Identifier: Apache-2.0
// Directed only for coverage and sensitivity. Last data octet arrives
// low nibble first. Either deliver it, or reset between the two nibbles.
reg [8:0] ticks = 0;
(* anyconst *) reg interrupt;
reg restarted = 0;
always @(posedge clk) begin
    ticks <= ticks + 1;
    assume (offer && !mute);
    assume (word == {32'h123456ab,4'hf,prefix == 60,1'b0});
    assume (rst == (interrupt && ticks == 166));
    if (rst) restarted <= 1;
    cover (stage == 3 && final_b && length == 64 && live && nibble == 10);
    cover (rst && stage == 2 && final_b && length == 64 && live && nibble == 11);
    cover (restarted && stage == 1 && count == 16 && live && nibble == 13);
end
endmodule
