// SPDX-License-Identifier: Apache-2.0
// Local NET clock. Let the unmodified scheduler choose the first slot.
`timescale 1ns/1ps
module client_tb;
  integer scenario, cycle;
  reg clk = 0, reset = 1, ready = 0, response = 0;
  reg [95:0] now = 0;
  reg [15:0] epoch = 0;
  wire [95:0] time_rw = {now[95:16], epoch};
  wire lookup, request, payload_valid, metadata_ready, reply_ready;
  wire [37:0] payload;
  wire [127:0] req;
  reg [15:0] port;
  reg [127:0] stamp = 0;
  reg [432:0] metadata = 0;
  reg [37:0] reply = 0;
  reg stamp_valid = 0, metadata_valid = 0, reply_valid = 0, check_delay = 0;
  always @(posedge clk) begin
    if (request) port <= req[47:32];
    if (check_delay && dut.cs==0 && (lookup || request)) $fatal(1,"early retry");
  end
  arty_top_core_client dut (
    .clk_net(clk), .rst(reset), .rst_net(reset), .time_rw(time_rw),
    .arp_lookup_ready(ready), .arp_lookup_valid(lookup),
    .arp_rsp_valid(response), .arp_rsp_data({1'b1,48'h020000000001}),
    .req4_ready(ready), .req4_valid(request),
    .req4_data(req), .pay4_data(payload), .pay4_valid(payload_valid), .pay4_ready(1'b1),
    .tx_stamp(stamp), .stamp_present(stamp_valid), .miss_ready(1'b1),
    .meta_data(metadata), .meta_valid(metadata_valid), .meta_ready(metadata_ready),
    .rep_data(reply), .rep_valid(reply_valid), .rep_ready(reply_ready),
    @QUIET@
  );

  task tick;
    begin
      #10 clk = 1;
      #10 clk = 0;
      now = now + 96'h55e63b88c2;
      cycle = cycle + 1;
    end
  endtask
  task jump;
    begin
      epoch = epoch + 1;
      now = now - (96'd1 << 64);
      #1;
    end
  endtask
  task cancelled;
    begin
      if ({lookup,request,dut.cancel_poll} !== 3'b001) $fatal(1,"missing cancellation");
      tick();
      #1;
      if (dut.is_scan !== 1) $fatal(1,"no scanner restart");
    end
  endtask
  // Receive a 48-byte RATE for the actual request. Echo its port and nonce.
  task rate_reply;
    integer i;
    reg [63:0] origin;
    reg [31:0] word;
    begin
      if (dut.cs !== 0) $fatal(1,"expected slot zero");
      for (i=0; i<12; i=i+1) begin
        #1;
        if (!payload_valid || payload[1:0] !== {i==11,1'b0}) $fatal(1,"bad request");
        if (i==10) origin[63:32] = payload[37:6];
        if (i==11) origin[31:0] = payload[37:6];
        tick();
      end
      stamp = {origin,now[95:32]};
      stamp_valid = 1;
      #1;
      if (dut.confirmed !== 1) $fatal(1,"TX not confirmed");
      tick();
      stamp_valid = 0;
      metadata = {1'b0,dut.up0_addr,128'd0,16'd123,port,16'd48,48'd0,now[95:32],epoch};
      metadata_valid = 1;
      #1;
      while (!metadata_ready && cycle<160) begin tick(); #1; end
      if (metadata_ready !== 1 || dut.m_hit !== 1) $fatal(1,"RATE metadata not accepted");
      tick();
      metadata_valid = 0;
      for (i=0; i<12; i=i+1) begin
        case (i)
          0: word = 32'h24000600;
          3: word = 32'h52415445;
          6: word = origin[63:32];
          7: word = origin[31:0];
          default: word = 0;
        endcase
        reply = {word,4'hf,i==11,1'b0};
        reply_valid = 1;
        #1;
        if (reply_ready !== 1) $fatal(1,"RATE payload not accepted");
        tick();
      end
      reply_valid = 0;
      while (dut.w_rate !== 1 && cycle<200) tick();
      if (dut.w_rate !== 1 || dut.server_slots !== 1) $fatal(1,"RATE not applied");
      tick();
      if (dut.kx0 !== 7) $fatal(1,"wrong RATE exponent");
      if (scenario==5) jump();
      // Accelerate the clock between observation windows. Leave a full
      // scan and time to service all other peers in each window.
      check_delay = 1;
      response = 1;
      repeat (96) tick();
      for (i=1; i<=127; i=i+1) begin
        now = now + (96'd1 << 64);
        repeat (96) tick();
      end
      now = now + (96'd63 << 58);
      repeat (96) tick();
      check_delay = 0;
      now = now + (96'd1 << 58);
      while (!(request && dut.cs==0) && cycle<13000) tick();
      if ((request && dut.cs==0) !== 1 || dut.kx0 !== 7) $fatal(1,"no retry at 128 s");
      tick();
    end
  endtask
  initial begin
    for (scenario = 0; scenario < 6; scenario = scenario + 1) begin
      reset = 1;
      ready = 0;
      response = 0;
      epoch = 0;
      now = 96'd100 << 64;
      cycle = 0;
      tick(); tick();
      reset = 0;
      while (dut.is_lkp !== 1 && cycle < 128) tick();
      if (dut.is_lkp !== 1) $fatal(1,"no lookup");
      repeat (3) tick();
      ready = 1;
      if (scenario == 1) begin
        jump(); cancelled();
      end else begin
        #1;
        if (lookup !== 1) $fatal(1,"lookup missing");
        tick();
        if (dut.is_lwt !== 1) $fatal(1,"no lookup wait");
        ready = 0;
        if (scenario == 2) jump();
        repeat (3) tick();
        response = 1;
        #1;
        if (scenario == 2) cancelled();
        else begin
          tick();
          response = 0;
          repeat (3) tick();
          if (dut.is_req !== 1) $fatal(1,"no UDP request phase");
          ready = 1;
          if (scenario == 3) begin
            jump(); cancelled();
          end else begin
            #1;
            if (request !== 1 || dut.cancel_poll !== 0) $fatal(1,"normal poll lost");
            tick();
            #1;
            if (dut.is_pay !== 1) $fatal(1,"payload did not start");
            if (scenario >= 4) rate_reply();
          end
        end
      end
      $display("PASS scenario=%0d cycles=%0d",scenario,cycle);
    end
    $finish;
  end
endmodule
