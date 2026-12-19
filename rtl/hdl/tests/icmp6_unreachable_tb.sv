// SPDX-License-Identifier: Apache-2.0
// Driven by tools/mixed/check_icmp6_unreachable.py. An error and a control
// packet compete while the next block stalls metadata, then payload.
module icmp6_unreachable_tb;
    reg clk = 0, rst = 1;
    always #10 clk = ~clk;
    reg [127:0] src, dst;
    reg [63:0] first, fragment;
    reg [15:0] udp_len, reply_len;
    localparam [47:0] MAC = 48'h020432145672;
    wire atomic = first[15:8] == 8'd44;
    wire [471:0] desc = {src, dst, 8'd17, udp_len, 8'd33, MAC, 1'b0, 64'd0,
                         first[59:32], atomic, fragment[55:48], fragment[34:33], fragment[31:0]};
    wire [335:0] expected = {MAC, src, dst, 8'd58, reply_len, 8'd64};
    localparam [335:0] OTHER = 336'hbbbbbbbb_001122334455;
    localparam [37:0] CONTROL = {32'h12345678, 6'b111110};
    reg [37:0] inputs [0:399], replies [0:399], word;
    reg mv = 0, dv = 0, cv = 0, cdv = 0, mr = 0, dr = 0;
    wire mready, dready, cready, cdready, iv, idv, uv, udv;
    wire [37:0] data;
    wire [335:0] req;
    arty_top_core_unreachable6 dut (
        .clk_net(clk), .rst_net(rst), .rst(rst),
        .meta_data(mv ? desc : 472'bx), .meta_valid(mv), .meta_ready(mready),
        .data_data(word), .data_valid(dv), .data_ready(dready),
        .control_meta_data(OTHER), .control_meta_valid(cv), .control_meta_ready(cready),
        .control_data_data(CONTROL), .control_data_valid(cdv), .control_data_ready(cdready),
        .udp_meta_ready(1'b1), .udp_data_ready(1'b1), .udp_meta_valid(uv), .udp_data_valid(udv),
        .icmp_meta_ready(mr), .icmp_meta_valid(iv), .icmp_meta_data(req),
        .icmp_data_ready(dr), .icmp_data_valid(idv), .icmp_data_data(data)
    );
    integer fd, n = 0, i, nin, nout, cycle, headers, beats;
    reg take_meta, take_data;
    always @(posedge clk) if (!rst && (uv || udv)) $fatal(1, "unexpected UDP forwarding");
    initial begin
        fd = $fopen("errors.txt", "r");
        if (!fd) $fatal(1, "vectors unavailable");
        while ($fscanf(fd, "%h %h %h %h %d %d", src, dst, first, fragment, udp_len, reply_len) == 6) begin
            nin = (udp_len + 3) / 4;
            nout = (reply_len + 3) / 4;
            for (i = 0; i < nin; i = i + 1) if ($fscanf(fd, "%h", inputs[i]) != 1) $fatal(1);
            for (i = 0; i < nout; i = i + 1) if ($fscanf(fd, "%h", replies[i]) != 1) $fatal(1);
            rst = 1; mr = 0; dr = 0;
            repeat (3) @(negedge clk);
            rst = 0; mv = 1;
            repeat (3) begin
                @(posedge clk);
                if (mready !== 0) $fatal(1, "descriptor consumed before ports");
                @(negedge clk);
            end
            for (i = 0; i < nin; i = i + 1) begin
                word = inputs[i]; dv = 1;
                @(posedge clk);
                if (dready !== 1 || mready !== (i == 0)) $fatal(1, "descriptor pair");
                @(negedge clk);
                mv = 0; dv = 0; word = 'x;
                if (i % 11 == 1) repeat (3) @(negedge clk);
            end
            cv = 1; cdv = 1;
            repeat (7) @(negedge clk);
            mr = 1; headers = 0; beats = 0;
            for (cycle = 0; cycle < 2000; cycle = cycle + 1) begin
                dr = (cycle % 7 < 3);
                @(posedge clk);
                if (iv) begin
                    if (headers == 0 && req !== expected) $fatal(1, "error header %0d", n);
                    if (headers == 1 && (beats != nout || req !== OTHER)) $fatal(1, "control header");
                    headers = headers + 1;
                end
                if (idv && dr) begin
                    if (beats < nout && (headers != 1 || data !== replies[beats]))
                        $fatal(1, "error %0d word %0d got %h want %h", n, beats, data, replies[beats]);
                    if (beats == nout && (headers != 2 || data !== CONTROL)) $fatal(1, "control data");
                    beats = beats + 1;
                end
                take_meta = cready; take_data = cdready;
                @(negedge clk);
                if (take_meta) cv = 0;
                if (take_data) cdv = 0;
            end
            if (headers != 2 || beats != nout + 1 || cv || cdv) $fatal(1, "packet count");
            n = n + 1;
        end
        $fclose(fd);
        if (n != 28) $fatal(1, "incomplete vectors");
        $display("PASS %0d ICMPv6 arbitration and quote cases", n);
        $finish;
    end
endmodule
