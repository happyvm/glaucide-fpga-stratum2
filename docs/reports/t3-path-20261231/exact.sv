// SPDX-License-Identifier: Apache-2.0
// One representative for each feasible (raw, nonempty, family, signed) class.
// The paired SAT check in check.py verifies the reduction.
module exact;
    reg [15:0] left, size;
    reg [1:0] mode;
    wire [63:0] base = mode[0] ? 64'h2021 : 64'h1e73;
    wire [63:0] latency;
    arty_top_core_lat dut(
        .clk_net(1'b0), .rst_net(1'b0), .rst_tx(1'b0), .rst(1'b0),
        .clk_tx(1'b0), .route(base), .signed_rw(mode[1]), .body_rw(size),
        .latency(latency));
    integer raw, work, total, residual, profile, frame, count;
    reg [63:0] expected;
    initial begin
        force dut.remaining = left;
        $display("ipv6,cmac,frame,classes");
        for (profile=0; profile<4; profile=profile+1) begin
            mode = profile;
            work = (mode[1] ? 170 : 40) + (mode[0] ? 5 : 0);
            for (frame=0; frame<2; frame=frame+1) begin
                count = 0;
                for (raw=frame ? 4 : 0; raw <= (frame ? 327675 : 65535); raw=raw+1) begin
                    size = !frame ? 0 : (raw/4 > 65535 ? 65535 : raw/4);
                    left = raw - size*4;
                    #1;
                    total = left + (size == 0 ? 0 : (size+24)*4);
                    if (total > 65535) total = 65535;
                    residual = total > work ? total-work : 0;
                    expected = base + 86 + (residual*64'd10995 + 64)/128;
                    if (latency !== expected || dut.wait_w !== residual[15:0] ||
                        dut.raw !== raw[18:0] || dut.queued !== total[15:0])
                        $fatal(1,"profile=%0d raw=%0d body=%0d got=%h expected=%h",
                               mode,raw,size,latency,expected);
                    count = count+1;
                end
                $display("%0d,%0d,%0d,%0d",mode[0],mode[1],frame,count);
            end
        end
    end
endmodule
