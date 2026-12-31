// SPDX-License-Identifier: Apache-2.0
// Drive transactions at the output of the NTP client, without a network.
`timescale 1ns/1ps
module loss;
    reg clk_net = 0, clk_sync = 0;
    reg rst = 1;
    wire rst_net = rst, rst_sync = rst;
    always #10 clk_net = !clk_net;
    integer phase;
    initial begin
        if (!$value$plusargs("phase=%d", phase)) $fatal(1,"phase");
        #(phase);
        forever #20 clk_sync = !clk_sync;
    end
    reg [15:0] generation = 0;
    wire [95:0] slow_time = {32'd8000000,48'b0,generation};
    wire [95:0] time_rw = slow_time;
    wire synced;
    wire [7:0] stratum;
    wire [31:0] ref_id, ref_id6, root_delay, root_disp;
    wire [63:0] ref_ts;
    wire [128:0] commands_tx_data;
    wire commands_tx_valid;
    wire commands_tx_ready = 1;
    reg [379:0] event_s;
    reg [18:0] event_m;
    integer withdraw;
    reg send_s = 0, send_m = 0;
    // INSERT_CHANNELS
    assign smp_tx_data = event_s;
    assign miss_tx_data = event_m[LOSS_WIDTH-1:0];
    assign smp_tx_valid = send_s;
    assign miss_tx_valid = send_m;
    // INSERT_SYNC

    integer edge_slow = 0;
    wire [452:0] stat = sync.engine.filter.stats_data;
    wire [15:0] epoch = sync.engine.filter.epoch;
    always @(posedge clk_net) if (!rst) begin
        if ((send_s && smp_tx_ready !== 1) || (send_m && miss_tx_ready !== 1) || (send_s && send_m))
            $fatal(1, "bad source handshake");
        if (send_s) $display("source_s %0d %0d %0d", edge_slow, event_s[379:364], event_s[363:362]);
        if (send_m) $display("source_m %0d %0d %0d", edge_slow, event_m[17:2], event_m[1:0]);
    end
    always @(posedge clk_sync) if (!rst) begin
        edge_slow <= edge_slow+1;
        if (sync.a_rx_valid && sync.c_rx_valid && sync.a_rx_ready)
            $display("priority %0d",edge_slow);
        if (sync.a_rx_ready)
            $display("sink_s %0d %0d %0d",edge_slow,sync.a_rx_data[379:364],sync.a_rx_data[363:362]);
        if (sync.c_rx_ready) begin
            $display("sink_m %0d %0d %0d",edge_slow,epoch,sync.c_rx_data[1:0]);
            $display("loss_word %0d",sync.c_rx_data);
        end
        if (sync.engine.filter.stats_valid) begin
            if (sync.engine.filter.stats_ready !== 1) $fatal(1,"bad sink handshake");
            $display("stat %0d %0d %0d %0d %0d %0d",edge_slow,stat[452:437],
                     stat[436:435],stat[434],stat[177:170],stat[63:0]);
        end
    end

    task measure(input [15:0] tag, input [1:0] peer, input [63:0] t4);
        begin
            @(negedge clk_net);
            generation = tag;
            while (smp_tx_ready !== 1) @(negedge clk_net);
            event_s = {tag,peer,64'd0,64'd524288,64'd256,t4,
                       8'd1,2'd0,32'h47505300,32'd0,32'd1};
            send_s = 1;
            @(negedge clk_net);
            send_s = 0;
        end
    endtask
    task lose(input [15:0] tag, input [1:0] peer);
        begin
            @(negedge clk_net);
            while (miss_tx_ready !== 1) @(negedge clk_net);
            generation = tag;
            event_m = {withdraw[0],tag,peer};
            withdraw = 0; // the eight trailing losses are ordinary timeouts
            send_m = 1;
            @(negedge clk_net);
            send_m = 0;
        end
    endtask
    integer prior, current, peer, mode, i;
    initial begin
        if (!$value$plusargs("withdraw=%d",withdraw)) withdraw=0;
        if (withdraw && LOSS_WIDTH != 19) $fatal(1,"withdrawal flag unavailable");
        if (!$value$plusargs("prior=%d",prior) || !$value$plusargs("current=%d",current) ||
            !$value$plusargs("peer=%d",peer) || !$value$plusargs("mode=%d",mode))
            $fatal(1,"parameters");
        repeat (8) @(negedge clk_net);
        generation = prior;
        rst = 0;
        // A sample of another peer occupies the filter, without forcing a stall.
        measure(prior, peer ^ 1, 64'd429496729600);
        repeat (16) @(negedge clk_net);
        case (mode)
            0,3: begin
                lose(prior,mode == 3 ? peer ^ 2 : peer);
                repeat (28) @(negedge clk_net);
                measure(current,peer,64'd858993459200);
            end
            1: begin
                measure(current,peer,64'd858993459200);
                repeat (28) @(negedge clk_net);
                lose(current,peer);
            end
            2,4: begin
                lose(mode == 2 ? prior : current,peer);
                repeat (1500) @(negedge clk_net);
                measure(current,peer,64'd858993459200);
            end
            default: $fatal(1,"mode");
        endcase
        // Eight well separated losses must expire exactly the latest sample.
        repeat (1500) @(negedge clk_net);
        for (i=0;i<8;i=i+1) begin
            lose(current,peer);
            repeat (900) @(negedge clk_net);
        end
        $display("done %0d",edge_slow);
        $finish;
    end
    initial begin #500000; $fatal(1,"timeout"); end
endmodule
