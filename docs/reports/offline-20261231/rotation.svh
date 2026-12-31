// SPDX-License-Identifier: Apache-2.0
// Observe the header that is continuously eligible for one of three
// physical sources. Include the tail of a packet already in progress.
(* anyconst *) reg [1:0] source;
wire wanted = source == 0 ? q0 : source == 1 ? h1_valid : h2_valid;
wire ours = source == 0 ? t0 : source == 1 ? t1 : t2;
reg [2:0] passed = 0, ended = 0;
reg [2:0] others = 0;
reg [2:0] masked = 0;
wire [2:0] winners = {t2,t1,t0};
always @(posedge clk_net) begin
    if (rst_net) begin
        passed <= 0;
        ended <= 0;
        others <= 0;
        masked <= 0;
    end else begin
        assert (!t3 && !h3_valid);
        assert (!wanted || !is_idle || !hdr_ready || take_h);
        assert (!(take_h && end_w));
        assert (passed <= 2 && ended <= passed + 1);
        assert (passed + ended <= 5);
        if (wanted && take_h && !ours) begin
            assert ((others & winners) == 0);
            assert (passed < 2);
        end
        if (wanted && passed + ended == 5) assert (is_idle && (!hdr_ready || ours));
        if (!wanted || ours) begin
            others <= 0;
            passed <= 0;
            ended <= 0;
        end else begin
            if (take_h) begin
                passed <= passed + 1;
                others <= others | winners;
            end
            if (end_w) ended <= ended + 1;
        end
        if (!h0_valid || t0) masked <= 0;
        else if (take_h && reserve && masked < 7) masked <= masked + 1;
        cover (source == 0 && ours && passed + ended == 5);
        cover (source == 1 && ours && passed + ended == 5);
        cover (source == 2 && ours && passed + ended == 5);
        cover (masked >= 4 && t0);
    end
end
endmodule
