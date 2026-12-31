// SPDX-License-Identifier: Apache-2.0
// Check every register value and profile against the exact 2^-32 s scale.
module convert;
    reg [15:0] left;
    reg [1:0] profile;
    wire [63:0] latency;
    wire [63:0] base = profile[0] ? 64'h2021 : 64'h1e73;
    arty_top_core_lat dut(
        .clk_net(1'b0), .rst_net(1'b0), .rst_tx(1'b0), .rst(1'b0),
        .clk_tx(1'b0), .route(base), .signed_rw(profile[1]), .body_rw(16'd0),
        .latency(latency));
    integer i, j, work, cycles;
    reg [63:0] actual, exact, diff, worst;
    initial begin
        $display("ipv6,cmac,samples,max_error_ntp_ticks");
        force dut.remaining = left;
        for (j=0; j<4; j=j+1) begin
            profile = j;
            work = (j/2 ? 170 : 40) + (j%2 ? 5 : 0);
            worst = 0;
            for (i=0; i<65536; i=i+1) begin
                left = i;
                #1;
                cycles = i > work ? i - work : 0;
                actual = latency - base - 86;
                exact = (cycles * 64'd85899345920 + 500000000) / 1000000000;
                diff = actual > exact ? actual - exact : exact - actual;
                if (^latency === 1'bx || diff > 60 || (!cycles && actual != 0))
                    $fatal(1, "bad delay at %d, profile %d, actual %d expected %d",i,j,actual,exact);
                if (diff > worst) worst = diff;
            end
            $display("%0d,%0d,65536,%0d", j%2, j/2, worst);
        end
    end
endmodule
