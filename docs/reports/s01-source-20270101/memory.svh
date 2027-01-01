// SPDX-License-Identifier: Apache-2.0
// Two SYS samples and one prefetch. A missing output implies equality
// with the write pointer sampled at the third preceding SYS edge.
reg [11:0] one=0, two=0, three=0;
reg [11:0] sent=0;
always @(posedge clk) begin
    if (rst) begin
        one<=0;
        two<=0;
        three<=0;
        sent<=0;
    end else begin
        one<=wgray;
        two<=one;
        three<=two;
        sent<=sent+send;
        assert (rgray==(rbin ^ (rbin >> 1)));
        assert (rbin==sent+valid);
        assert (wgray_r1==one && wgray_r2==two);
        assert (valid || rgray==three);
        assert (out_valid==(valid && out_ready));
        cover (valid && !out_ready);
        cover (!valid && rgray!=wgray_r2);
    end
end
endmodule
