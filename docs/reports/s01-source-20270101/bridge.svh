// SPDX-License-Identifier: Apache-2.0
// An empty NET sample rules out both writes between the two NET
// samples taken two and three NET periods earlier.
(* anyconst *) reg skew;
reg [1:0] phase=0;
reg [5:0] missed=63;
reg mid=0;
always @(posedge clk) begin
    if (rst) begin
        phase<=0;
        missed<=63;
        mid<=0;
    end else begin
        assert (reads-r2<=5'd2);
        assume (f_w==!phase[0]);
        assume (f_r==(phase==skew));
        phase<=phase+1;
        if (f_w) missed<={missed[4:0],!full && !inp_valid};
        if (f_r && out_valid) mid<=!out_data[1];
        if (f_r && empty) assert (missed[5] && missed[4]);
        cover (f_r && mid && empty && missed[4] && skew);
        cover (f_r && mid && empty && missed[4] && !skew);
    end
end
endmodule
