// SPDX-License-Identifier: Apache-2.0
// Local NET interface, no external traffic. Synthetic confirmation after a
// complete transfer. Keep both data and metadata stable while stalled.
module cache_tb;
  reg clk=0, reset=1, v6=0, auth=0, meta_v=0, data_v=0, ready=0;
  reg [63:0] rx, now_word, latency, ask, nonce, client_rx;
  reg [127:0] stamp=0;
  reg [11:0] tag=0;
  reg [37:0] payload=0;
  reg [31:0] requests[0:1023];
  reg [31:0] packet[0:16];
  integer seq, base, size, cycle=0, index=0, count, pauses, group_id;
  integer hits, promotions, evictions, misses, rate_count, normal_count;
  wire [432:0] metadata={v6,128'd2,128'd3,16'd50000,16'd123,
                         auth ? 16'd68 : 16'd48,48'h020000000002,rx,16'd0};
  wire mr4,mr6,dr4,dr6,valid;
  wire [37:0] reply;
  arty_top_core_server dut(
    .clk_net(clk),.rst_net(reset),.rst(reset),
    .meta4_data(metadata),.meta4_valid(meta_v && !v6),.meta4_ready(mr4),
    .req4_data(payload),.req4_valid(data_v && !v6),.req4_ready(dr4),
    .meta6_data(metadata),.meta6_valid(meta_v && v6),.meta6_ready(mr6),
    .req6_data(payload),.req6_valid(data_v && v6),.req6_ready(dr6),
    .time_rw({now_word,32'd0}),.synced(1'b1),.stratum(8'd2),
    .ref_id(32'd11),.ref_id6(32'd12),.ref_ts(64'd12345),
    .root_delay(32'd5),.root_disp(32'd6),.precision(8'hec),.tx_latency(latency),
    .rate_limit(16'd8),.kod_enable(1'b1),.hash_key(64'd1),.leak(16'd4096),
    .tx_stamp(stamp),.stamp_tag(tag),.reply_meta_ready(ready),.reply_ready(ready),
    .reply_data(reply),.reply_valid(valid));
  task step;
    begin
      #1 clk=1; #1 clk=0;
      cycle=cycle+1;
      if (cycle>50000) $fatal(1,"timeout");
    end
  endtask
  task restart;
    begin
      reset=1; ready=0; step(); step(); reset=0;
      repeat(2048) step();
      if (dut.xl_initializing!==0 || dut.xl_rows_ready!==0) $fatal(1,"clear length");
      step();
      if (dut.xl_rows_ready!==1) $fatal(1,"clear release");
    end
  endtask
  task transact;
    integer i,waits;
    reg [10:0] slot;
    reg [63:0] exp2,exp3,exp_origin;
    reg [319:0] expected;
    reg rate,prior,main;
    begin
      // 0..11 exercise the same address. 12..14 are fresh era cases.
      base=seq*17;
      rx=(64'd100+group_id*4)<<32;
      rx=rx+(seq+1)*10000;
      if (seq==12) rx=64'hffffffffffffffff;
      if (seq==13) rx=0;
      if (seq==14) rx=64'd77;
      ask={requests[base+6],requests[base+7]};
      client_rx={requests[base+8],requests[base+9]};
      nonce={requests[base+10],requests[base+11]};
      // The signed pipeline adds a fixed offset. Drive predicted T3 to a
      // selected value without changing any internal register.
      now_word=(seq==13 ? 64'd0 : seq>=12 ? rx : rx+500) - (auth ? 64'h2bf5 : 0);
      latency=0;
      meta_v=1; #1;
      if ((v6 ? mr6 : mr4)!==1) $fatal(1,"metadata");
      step(); meta_v=0;
      for(i=0;i<size;i=i+1) begin
        data_v=0;
        if (i==8 || i==10) repeat(3) step();
        payload={requests[base+i],4'hf,i==size-1,1'b0};
        data_v=1; #1;
        if ((v6 ? dr6 : dr4)!==1) $fatal(1,"body");
        step();
      end
      data_v=0;
      waits=0;
      while (dut.done!==1 && waits<400) begin step(); waits=waits+1; end
      if (dut.done!==1 || dut.go!==1 || dut.valid_w!==1 || dut.signed_w!==auth)
        $fatal(1,"decision %d %d",group_id,seq);
      slot=dut.xl_lookup_slot;
      if (slot[10]!==auth || (auth && slot[9:0] !== (v6 ? 1023 : 0))) $fatal(1,"slot");
      rate=dut.go_k;
      if (seq<8 || seq>=12) if (rate!==0) $fatal(1,"quota");
      prior=seq==4 || seq==6;
      main=seq==5;
      if ({dut.xl_reply,dut.main_hit,dut.old_hit} !== {prior||main,main,prior})
        begin step(); $fatal(1,"lookup %d %d",group_id,seq); end
      if (main || prior) hits=hits+1;
      if (seq==3 || seq==7) misses=misses+1;
      if (rate) rate_count=rate_count+1;
      else normal_count=normal_count+1;
      exp2=rate ? {nonce[63:2],2'b10} : rx==0 ? 1 : rx;
      exp3=rate ? {nonce[63:2],2'b11} : (main || prior) ? ask+1 :
           seq==12 ? 1 : seq==13 ? 2 : seq==14 ? 78 : rx+500;
      exp_origin=prior || main ? client_rx : nonce;
      expected={rate ? 32'he40006ec : 32'h240206ec,32'd5,32'd6,
                rate ? 32'h52415445 : v6 ? 32'd12 : 32'd11,
                rate ? 64'd0 : 64'd12345,exp_origin,exp2};
      step();
      repeat(3) step();
      ready=1; #1;
      if (dut.reply_meta_valid!==1) $fatal(1,"metadata wait");
      step(); count=0; pauses=0;
      while (count<size) begin
        if (dut.st==7) begin
          pauses=pauses+1; step();
        end else begin
          ready=0;
          repeat(2) begin #1; if (valid!==0) $fatal(1,"stall"); step(); end
          ready=1; #1;
          if (valid!==1 || reply[5:0]!=={4'hf,count==size-1,1'b0}) $fatal(1,"stream");
          packet[count]=reply[37:6];
          if (count==size-1) begin
            if (dut.promote) promotions=promotions+1;
            if (dut.eviction) evictions=evictions+1;
            if (seq<=7 && dut.promote!==(seq!=0 && seq!=5)) $fatal(1,"promotion");
            if (seq==2 && dut.eviction!==1) $fatal(1,"eviction");
          end
          step();
          // Change prediction after offset 40. The low word must stay frozen.
          if (count==10) latency=64'd87654;
          count=count+1;
        end
      end
      ready=0;
      if (pauses!=(auth?120:0)) $fatal(1,"signing pause");
      for(i=0;i<10;i=i+1)
        if (packet[i]!==expected[319-i*32-:32]) $fatal(1,"header %d %d %d",group_id,seq,i);
      if ({packet[10],packet[11]}!==exp3 || exp3===exp2 || exp3==0 || exp2==0)
        $fatal(1,"dates %d %d",group_id,seq);
      if (!rate) begin
        tag={1'b1,slot}; stamp={exp2,exp2+64'd1}; step(); tag=0; stamp=0;
      end
      index=index+1;
    end
  endtask
  initial begin
    for(group_id=0;group_id<4;group_id=group_id+1) begin
      v6=group_id[1]; auth=group_id[0]; size=auth?17:12;
      hits=0;promotions=0;evictions=0;misses=0;rate_count=0;normal_count=0;
      $readmemh($sformatf("req%0d.hex",group_id),requests,0,254);
      for(seq=0;seq<15;seq=seq+1) begin
        if(seq==0 || seq>=12) restart();
        transact();
      end
      if (hits!=3 || misses!=2 || !promotions || !evictions || !rate_count) $fatal(1,"missing case");
      $display("PASS %0d %0d %0d %0d %0d %0d %0d",group_id,hits,misses,promotions,evictions,normal_count,rate_count);
    end
    if(index!=60) $fatal(1,"incomplete");
    $finish;
  end
endmodule
