// SPDX-License-Identifier: Apache-2.0
  bit pair, mute=0;
  integer drop_at, run, offered=0, fired=0, stamps=0;
  initial begin
    pair=$test$plusargs("pair");
    if (!$value$plusargs("except=%d",drop_at) ||
        !$value$plusargs("test=%d",run) || !$value$plusargs("due=%d",due)) $fatal(1,"args");
    @(negedge rst);
    repeat(5000) @(negedge net);
    dut.core.client.m_tm[0][31:0]=dut.core.client.now_t-32'd2;
    if (pair) begin
      repeat(due-5000) @(negedge net);
      dut.core.client.m_tm[1][95:64]=dut.core.client.now_t-32'd16;
    end
  end
  // Return control only. Keep the underlying MII and return FIFO active.
  always @(negedge net) mute=(stamps+1==drop_at && dut.core.client_present);
  always @(posedge net) if (!rst) begin
    if (dut.core.client.w_t40) begin
      fired=fired+1;
      $display("POLL %0d %0d %0d %0d %0d %0d",$time,dut.core.client.ix,
                dut.core.client.now_t,dut.core.client.kx_s,dut.core.client.group_at,full);
    end
    if (dut.core.client.send_q4) begin
      offered=offered+1;
      $display("OFFER %0d %0d %0d %0d",$time,dut.core.client.ix,dut.core.client.now_t,full);
    end
    if (dut.core.client_present) begin
      stamps=stamps+1;
      $display("ACK %0d %0d %0d %0d %0d",$time,dut.core.client.now_t,mute,
            dut.core.client.confirmed,dut.core.client.hits);
    end
    if (dut.core.client.w_deny || dut.core.client.w_rate)
        $display("KOD %0d %0d %0d %0d %0d %0d",$time,dut.core.client.ix,dut.core.client.now_t,
            dut.core.client.w_deny,dut.core.client.awaiting_tx,dut.core.client.server_slots);
    if (dut.core.client.is_chk)
        $display("CHK %0d %h %0d %0d",$time,dut.core.client.hdr[31:0],dut.core.client.auth,dut.core.client.f_out);
    if (dut.core.client.w_dl)
        $display("EXPIRE %0d %0d %0d %0d",$time,dut.core.client.ix,dut.core.client.now_t,dut.core.client.lost);
    if (dut.core.client.w_dead)
        $display("RETIRED %0d %0d",$time,dut.core.client.ix);
    if (dut.core.client.samples_valid) $fatal(1,"KoD produced a sample");
  end
  // Skip idle time by changing only the SYS accumulator. Probe the
  // preceding tick before the first eligible tick at the new exponent.
  task automatic age(input integer ticks);
    begin
      @(negedge clk);
      dut.core.clock.acc=dut.core.clock.acc+({64'd0,ticks[31:0]}<<58);
      repeat(1200) @(negedge net);
    end
  endtask
  task automatic countdown(input integer target);
    reg [31:0] origin;
    begin
      origin=pair ? dut.core.client.rate_at0 :
        (dut.core.client.tx_anchor[0] ? dut.core.client.m_t1[0][57:26] : dut.core.client.m_tm[0][95:64]);
      if (offered!=target) $fatal(1,"early before wait");
      age(origin+8191-dut.core.client.now_t);
      $display("BEFORE %0d %0d %0d %0d",$time,origin,dut.core.client.now_t,offered);
      if (offered!=target) $fatal(1,"early at 8191");
      age(1);
      $display("AFTER %0d %0d %0d %0d",$time,origin,dut.core.client.now_t,offered);
      if (offered!=target+1) $fatal(1,"missing at 8192");
    end
  endtask
  initial begin
    @(negedge rst);
    if (run!=0) begin
      repeat(due+50000) @(negedge net);
      if (run==1) begin
        age(3*64);
        if (drop_at==2 && pair) begin
          repeat (2250000) @(negedge net);
          if (dut.core.client.awaiting_tx!=0) $fatal(1,"missing loss detection");
        end
        countdown(pair?2:1);
        age(3*64);
        if (drop_at==(pair?3:2)) begin
          repeat (2250000) @(negedge net);
          if (dut.core.client.awaiting_tx!=0) $fatal(1,"missing loss detection");
        end
        countdown(pair?3:2);
      end else begin
        repeat (3) age(1024*64);
        if (!dut.core.client.dd0 || (pair && !dut.core.client.dd1)) $fatal(1,"not denied");
      end
      $display("CHECKED %0d %0d %0d %0d",$time,fired,offered,stamps);
    end
  end
