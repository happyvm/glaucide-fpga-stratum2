// SPDX-License-Identifier: Apache-2.0
// Exercise the longest sampling gap and wrap during the first snapshot sweep.
module rollover;
    reg clk=0, rst=1;
    wire a,b;
    localparam [31:0] SEED = 32'hffffffda;
    arty_debug_uart_ref #(100000,100000,67,32,45) gold(clk,rst,3'd5,32'hffffffff,1440'b0,a);
    arty_debug_uart #(100000,100000,67,32,45) trial(clk,rst,3'd5,32'hffffffff,1440'b0,b);
    reg seed_now=0;
    genvar i;
    for (i=0;i<32;i=i+1) begin: init_count
        initial begin
            wait (seed_now);
            gold.counters[i].count = SEED;
            trial.live[i] = SEED[5:0];
            trial.totals[i] = SEED;
        end
    end
    reg [31:0] seen=0;
    integer lines=0, bytes_sent=0, cycles=0;
    initial begin
        repeat (260000) begin
            if (cycles==3) rst=0;
            if (cycles==38) seed_now=1;
            #1;
            if (!rst && gold.start_report) begin
                lines=lines+1;
                seen[trial.scan]=1;
            end
            if (gold.active && gold.bits_left==0) begin
                if (gold.next_byte !== trial.next_byte || ^trial.next_byte === 1'bx)
                    $fatal(1,"byte mismatch %0d",cycles);
                bytes_sent=bytes_sent+1;
            end
            clk=1; #1;
            if (a !== b || ^b === 1'bx) $fatal(1,"TX mismatch %0d",cycles);
            cycles=cycles+1;
            clk=0;
            if (lines==32 && !gold.active && gold.bits_left==0) begin
                if (!(&seen) || bytes_sent!=32*697) $fatal(1,"coverage");
                $display("PASS rollover cycles=%0d phases=32 bytes=%0d", cycles,bytes_sent);
                $finish;
            end
        end
        $fatal(1,"timeout");
    end
endmodule
