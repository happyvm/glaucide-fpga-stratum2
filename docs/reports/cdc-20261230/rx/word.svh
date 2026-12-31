// SPDX-License-Identifier: Apache-2.0
// Observe any one location in the original RAM. Account for the extra
// output register between a read (fetch) and delivery to the consumer.
(* anyconst *) reg [10:0] watched;
reg stored = 0;
reg [37:0] latest = 0, expected = 0;
reg expecting = 0, occupied = 0;
always @* begin
    assume (!rst_rx && !rst);
    // Consequence of pointer bounds proved separately in monitor.svh.
    assume (!(push && fetch && wbin[10:0] == rbin[10:0]));
end
always @(posedge clk_rx) begin
    if (inp_valid && inp_ready && wbin[10:0] == watched) begin stored <= 1; latest <= inp_data; end
end
always @(posedge clk) begin
    if (fetch) begin
        expecting <= stored && (rbin[10:0] == watched);
        expected <= latest;
    end else if (out_ready) expecting <= 0;
    occupied <= fetch || (occupied && !out_ready);
end
always @($global_clock) begin
    if (stored) assert (mem[watched] == latest);
    assert (valid == occupied);
    assert (out_valid == (occupied && out_ready));
    if (expecting) begin
        assert (occupied && word == expected);
        if (out_valid) assert (out_data == expected);
    end
    cover (expecting && !out_ready && expected != 0);
    cover (expecting && out_valid && out_data != 0 && fetch);
end
endmodule
