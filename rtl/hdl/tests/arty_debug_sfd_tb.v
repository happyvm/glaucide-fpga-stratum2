`timescale 1ns/1ps
module arty_debug_sfd_tb;
    reg clk=0, clk_net=0, rst=1;
    always #5 clk=~clk;
    always #10 clk_net=~clk_net;
    reg commit=0, header_port=0, reply=0, ipv6=0, signed_reply=0, tx_done=0;
    reg [5:0] write_slot=0, read_slot=0;
    reg [15:0] destination_port=0;
    reg [63:0] rx_stamp=0, tx_stamp=0;
    wire toggle;
    wire [32:0] sample;
    wire [575:0] snapshot;
    arty_debug_sfd_source src(.clk(clk), .rst(rst), .commit(commit),
        .write_slot(write_slot), .read_slot(read_slot), .header_port(header_port),
        .destination_port(destination_port), .reply(reply), .ipv6(ipv6),
        .signed_reply(signed_reply), .tx_done(tx_done), .rx_stamp(rx_stamp),
        .tx_stamp(tx_stamp), .toggle(toggle), .sample(sample));
    arty_debug_sfd_ring ring(.clk(clk_net), .rst(rst), .toggle(toggle),
        .sample(sample), .snapshot(snapshot));
    task enqueue(input [15:0] port, input valid_reply, v6, auth);
        @(negedge clk); destination_port=port; header_port=1;
        @(negedge clk); header_port=0; reply=valid_reply; ipv6=v6; signed_reply=auth; commit=1;
        @(negedge clk); commit=0; write_slot=write_slot+1'b1;
        repeat(3) @(negedge clk);
    endtask
    task complete(input [63:0] rx, tx, input success);
        @(negedge clk); rx_stamp=rx; tx_stamp=tx; tx_done=success;
        @(negedge clk); tx_done=0; read_slot=read_slot+1'b1;
        repeat(12) @(negedge clk);
    endtask
    task check_word(input integer slot, input [31:0] word);
        if(snapshot[511-32*slot -:32] !== word)
            $fatal(1,"slot %0d got %h want %h",slot,snapshot[511-32*slot -:32],word);
    endtask
    integer i;
    initial begin
        repeat(4) @(negedge clk_net); rst=0;
        // Four queued packets may complete long after commit. Include a
        // foreign port, KoD (reply=0), and a failed TX between good probes.
        enqueue(20000,1,0,0);
        enqueue(1000,1,0,0);
        enqueue(20001,1,0,1);
        enqueue(20002,0,1,0);
        enqueue(20003,1,1,0);
        enqueue(20004,1,1,0);
        enqueue(20005,1,1,1);
        complete(64'hfffffffffffffff0,64'h0000000000000005,1);
        complete(10,20,1);
        complete(1000,1200,1);
        complete(10,20,1);
        complete(200,300,0); // underrun, no sample
        complete(1000,1400,1);
        complete(1000,1800,1);
        if(snapshot[575:544]!==4 || snapshot[543:512]!==0) $fatal(1,"initial counts");
        check_word(0,32'd21); check_word(1,32'h400000c8);
        check_word(2,32'h80000190); check_word(3,32'hc0000320);
        enqueue(20004,1,1,1); complete(100,99,1); // time moved backwards
        enqueue(20004,1,1,1); complete(100,64'h40000064,1); // over 250 ms
        enqueue(20004,1,1,1); complete(0,100,1); // unknown RX time
        if(snapshot[575:544]!==4 || snapshot[543:512]!==3) $fatal(1,"rejection counts");
        // Exercise both the ring and the parallel 64-entry cookie index wrap.
        for(i=0;i<70;i=i+1) begin
            enqueue(20255,1,0,0); complete(100,200+i,1);
        end
        if(snapshot[575:544]!==74 || snapshot[543:512]!==3) $fatal(1,"wrap counts");
        for(i=0;i<16;i=i+1) check_word((58+i)%16,154+i);
        @(negedge clk_net); rst=1;
        repeat(4) @(negedge clk_net); rst=0;
        repeat(4) @(negedge clk_net);
        if(snapshot!==0) $fatal(1,"reset snapshot");
        $display("PASS SFD probe classification, pairing, overflow, wrap and reset");
        $finish;
    end
endmodule
