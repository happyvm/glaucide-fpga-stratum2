// SPDX-License-Identifier: Apache-2.0
// Compteur binaire indépendant. Écart exact modulo 4 entre échantillons.
reg [1:0] binary = 0, sampled = 0, recent = 0, prior = 0;
always @(posedge clk_tx) binary <= binary + 1;
always @(posedge clk) begin
    sampled <= binary;
    recent <= sampled;
    prior <= recent;
end
function automatic [1:0] johnson(input [1:0] number);
    johnson = {number[1]^number[0], number[1]};
endfunction
wire [1:0] difference = recent - prior;
always @* begin
    assume(!rst && !rst_tx);
    assert(phase == johnson(binary));
    assert(phase1 == johnson(sampled));
    assert(phase2 == johnson(recent));
    assert(phase3 == johnson(prior));
    assert(tick == (difference != 0));
    cover(difference == 1 && tick);
    cover(difference == 2 && tick);
    cover(difference == 3 && tick);
end
endmodule
