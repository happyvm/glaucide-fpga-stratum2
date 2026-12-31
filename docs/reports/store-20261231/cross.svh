// SPDX-License-Identifier: Apache-2.0
// Reference counters advance only on observed port transfers.
reg [4:0] writes = 0, reads = 0;
reg [4:0] w1 = 0, w2 = 0, r1 = 0, r2 = 0;
wire [4:0] used = writes-reads;
wire [4:0] retained = writes-r2;
wire [4:0] available = w2-reads;
(* anyconst *) reg [3:0] slot;
wire [3:0] offset = slot-reads[3:0];
reg stored = 0;
reg [37:0] data;
function automatic [4:0] gray;
    input [4:0] value;
    gray = value ^ (value >> 1);
endfunction
always @(posedge clk) begin
    assume (rst_net == rst);
    if (rst) begin
        assume (f_w && f_r);
        writes <= 0;
        reads <= 0;
        w1 <= 0;
        w2 <= 0;
        r1 <= 0;
        r2 <= 0;
        stored <= 0;
    end else begin
        if (f_w) begin
            r1 <= reads;
            r2 <= r1;
            if (inp_ready) begin
                writes <= writes + 1;
                if (writes[3:0] == slot) begin
                    data <= inp_data;
                    stored <= 1;
                end
            end
        end
        if (f_r) begin
            w1 <= writes;
            w2 <= w1;
            if (out_valid) reads <= reads + 1;
        end
    end
    assert (wbin == writes && wgray == gray(writes));
    assert (rbin == reads && rgray == gray(reads));
    assert (wgray_r1 == gray(w1) && wgray_r2 == gray(w2));
    assert (rgray_w1 == gray(r1) && rgray_w2 == gray(r2));
    assert (used <= retained && retained <= 16);
    assert (used <= writes-r1 && writes-r1 <= retained);
    assert (available <= w1-reads && w1-reads <= used);
    assert (full == (retained == 16) && empty == (available == 0));
    assert (inp_ready == (retained != 16 && inp_valid));
    assert (out_valid == (available != 0 && out_ready));
    assert (!stored || data == mem[slot]);
    if (offset < used) assert (stored);
    if (offset == 0 && out_valid) assert (data == out_data);
    if (f_w && f_r && inp_ready && out_valid) assert (wbin[3:0] != rbin[3:0]);
end
`ifdef WITNESSES
reg [7:0] step = 0;
always @(posedge clk) begin
    step <= step+1;
    assume (!rst && f_r && f_w == step[0] && slot == 0);
    assume (inp_valid == (step < 80) && out_ready == (step >= 36));
    cover (full && used == 16 && !inp_ready);
    cover (full && used < 16 && out_valid);
    cover (out_valid && reads == 31);
    cover (step > 80 && empty && used == 0 && stored);
end
`endif
endmodule
