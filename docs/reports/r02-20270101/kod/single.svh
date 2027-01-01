// SPDX-License-Identifier: Apache-2.0
    integer phase;
    reg [63:0] first;
    initial begin
        kind=2;
        if (!$value$plusargs("peer=%d",peer) || !$value$plusargs("phase=%d",phase))
            $fatal(1,"parameters");
        now=64'hf1234567_00000000;
        generation=16'h4100;
        repeat (8) @(negedge clk);
        rst=0;
        repeat (64) @(negedge clk);
        now=now+SECOND;
        request();
        first=now;
        repeat (phase) @(negedge clk);
        unusable(0,"RATE");
        while (!dut.is_miss) @(negedge clk);
        repeat (12) @(negedge clk);
        now=first+16*SECOND;
        if (!dut.kr || !dut.is_miss || sent!=1 || grants!=0) $fatal(1,"bad stall");
        polling=1;
        grant=1;
        @(negedge clk);
        grant=0;
        repeat(64) @(negedge clk);
        if (sent>2 || grants!=1 || kods!=1 || replies!=1) $fatal(1,"bad count");
        if (sent==2) begin
            $display("SENT 16");
            $finish;
        end
        now=first+32*SECOND-1;
        repeat(64) @(negedge clk);
        if (sent!=1 || dut.is_lkp || dut.is_req || dut.is_pay) $fatal(1,"early");
        now=first+32*SECOND;
        repeat(64) @(negedge clk);
        if (sent!=2 || grants!=1 || kods!=1) $fatal(1,"bad count");
        $display("SENT 32");
        $finish;
    end
    initial begin #200000; $fatal(1,"timeout"); end
endmodule
