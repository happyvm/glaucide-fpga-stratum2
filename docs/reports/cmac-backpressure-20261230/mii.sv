// SPDX-License-Identifier: Apache-2.0
// Clocks and nibble encoding follow rtl/hdl/tests/arty_channels_tb.sv.
`timescale 1ns/1ps
module cmac_mii;
  reg clk=0, net=0, sync=0, rx=0, tx=0, rst=1;
  always #5 clk = !clk;
  initial begin #5; forever #10 net = !net; end
  initial begin #15; forever #20 sync = !sync; end
  initial begin #2; forever #20 rx = !rx; end
  initial begin #8; forever #20 tx = !tx; end
  reg [4:0] symbol=0;
  wire [3:0] txd;
  wire tx_en;
  arty_top dut(
`ifdef GLAUCIDE_SEPARATE_PHY_RESET
    .rst_phy(rst),
`endif
    .clk(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .rst(rst), .rst_net(rst), .rst_sync(rst), .rst_rx(rst), .rst_tx(rst),
    .rxd(symbol[3:0]), .rx_dv(symbol[4]), .rx_er(1'b0), .mdio_i(1'b1),
    .txd(txd), .tx_en(tx_en)
  );

  integer cycle=0, headers=0, sample_count=0, confirmations=0;
  integer full=0, full_verify=0, queued=0, verifying=0, signing=0, overlap=0;
  integer plain4_wait=0, plain6_wait=0;
  integer server_verify=0, server_sign=0, server_polls=0, server_client=0;
  reg [127:0] stamp [0:1];
  integer round, token;
  `define C dut.core
  `define CLIENT dut.core.client
  `define STORE dut.core.tx_path.store
  always @(negedge tx) begin
    cycle=cycle+1;
    if (!rst && (tx_en===1'bx || dut.und)) $fatal(1,"TX fault");
    if (tx_en) $display("TX %0d %x",cycle,txd);
  end
  always @(posedge dut.rsfd) $display("RX %0d",$time);
  always @(posedge dut.tsfd) $display("SFD %0d",$time);
  always @(posedge clk) if (!rst) begin
    if (`STORE.commit) $display("COMMIT %0d",$time);
    if (`STORE.send) $display("DONE %0d %0d %0d %0d",$time,`STORE.stamps_data[139],
                              `STORE.stamps_data[127:64],`STORE.stamp);
    if (`STORE.rewind) $fatal(1,"TX aborted");
  end
  always @(posedge net) if (!rst) begin
    if (`C.cq4_tx_valid || `C.cq6_tx_valid)
      $display("POLL %0d %0d %0d",$time,`C.cq6_tx_valid,tx_en);
    if (`C.client_present) begin
      if (!`CLIENT.confirmed) $fatal(1,"unmatched completion");
      stamp[`CLIENT.stamp_slot]=`C.tx_stamp;
      confirmations=confirmations+1;
      $display("CONFIRM %0d %0d %0d",$time,`C.tx_stamp[127:64],`C.tx_stamp[63:0]);
    end
    if (`CLIENT.take_m) begin
      headers=headers+1;
      $display("META %0d %0d %0d %0d %0d",$time,`CLIENT.m_idx,`CLIENT.meta_data[143:128],
                `CLIENT.meta_data[79:16],tx_en);
    end
    if (`CLIENT.rx_done)
      $display("END %0d %0d %0d %0d %0d %0d %0d %0d %0d",$time,`CLIENT.cs,`CLIENT.hdr[31:0],
                `CLIENT.oke,`CLIENT.rx_ok,tx_en,`CLIENT.hit,`CLIENT.f_out,`CLIENT.reply_current);
    if (`CLIENT.w_auth) $display("AUTH %0d %0d %0d",$time,`CLIENT.cs,`CLIENT.hdr[31:0]);
    if (`CLIENT.is_sign) signing=signing+1;
    if (`CLIENT.is_verify) verifying=verifying+1;
    if (`C.server.aes_run) begin
      if (`C.server.verifying) server_verify=server_verify+1;
      else server_sign=server_sign+1;
      if (`CLIENT.awaiting_tx[1:0]==2'b11) server_polls=server_polls+1;
      if (`CLIENT.is_verify) server_client=server_client+1;
    end
    if (!`C.cp_tx_ready) full=full+1;
    if (!`C.cp_tx_ready && `CLIENT.is_verify) full_verify=full_verify+1;
    if (!`C.cp_tx_ready && `CLIENT.is_verify && `C.cm_rx_valid && !`C.cm_rx_ready &&
        `C.cm_rx_data[143:128]==16'd48) begin
      if (`C.cm_rx_data[432]) plain6_wait=plain6_wait+1;
      else plain4_wait=plain4_wait+1;
    end
    if (`C.cm_rx_valid && !`C.cm_rx_ready) queued=queued+1;
    if (`CLIENT.is_verify && tx_en) overlap=overlap+1;
    if (`C.smp_tx_valid && `C.smp_tx_ready) begin
      sample_count=sample_count+1;
      $display("SAMPLE %0d %0d",$time,`C.smp_tx_data);
    end
    if (`C.miss_tx_valid || `CLIENT.w_kod) $fatal(1,"unexpected miss or KoD");
  end
  always @(posedge sync) if (!rst) begin
    if (`C.sync.engine.samples_valid && `C.sync.engine.samples_ready)
      $display("FILTER %0d %0d",$time,`C.sync.engine.samples_data);
    if (`C.sync.engine.st_tx_valid && `C.sync.engine.st_tx_ready)
      $display("STAT %0d %0d",$time,`C.sync.engine.st_tx_data);
  end

  task automatic feed(input string path);
    integer fd;
    begin
      fd=$fopen(path,"r");
      if (!fd) $fatal(1,"missing %s",path);
      while (!$feof(fd)) begin
        if ($fscanf(fd,"%h\n",symbol)!=1) $fatal(1,"bad MII symbols");
        @(negedge rx);
      end
      $fclose(fd);
      symbol=0;
    end
  endtask
  task advance;
    begin
      // Skip only the initial poll stagger and the neighbour retry.
      // No packet, MAC, input queue, grant, or confirmation is forced.
      @(negedge clk);
      `C.clock.acc = `C.clock.acc + (96'd1 << 62);
      $display("ADVANCE %0d",$time);
      @(negedge rx);
    end
  endtask
  initial begin
    repeat (12) @(negedge rx);
    rst=0;
    repeat (800) @(negedge rx);
    advance();
    repeat (750) @(negedge rx);
    feed("neighbors.hex");
    repeat (650) @(negedge rx);
    fork
      feed("echo.hex");
      begin
        @(posedge tx_en);
        repeat (10) @(negedge rx);
        advance();
      end
    join
    repeat (4200) @(negedge rx);
    if (confirmations!=2) $fatal(1,"only %0d polls confirmed",confirmations);
    // Let the test driver return frames signed with the nonce and SFD stamp
    // actually observed on this poll. The simulation clock stops during I/O.
    for (round=0; round<4; round=round+1) begin
      if (round!=0) begin
        $display("NEXT %0d",round);
        @(negedge clk);
        `C.clock.acc = `C.clock.acc + (96'd2 << 64);
        wait(confirmations == 2*(round+1));
        @(negedge rx);
      end
      $display("ASK %0d %0d %0d %0d %0d",round,stamp[0][127:64],stamp[0][63:0],
               stamp[1][127:64],stamp[1][63:0]);
      $fflush();
      if ($fscanf(32'h80000000,"%d",token)!=1 || token!=round) $fatal(1,"stimulus sync");
      feed("stream.hex");
      repeat (1900) @(negedge rx);
      $display("STATUS %0d %0d %0d %0d",round,`C.synced,`C.stratum,`C.time_rw[15:0]);
      $display("TOTAL %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",headers,sample_count,signing,
               verifying,full,full_verify,queued,overlap,plain4_wait,plain6_wait);
      if (round==3) begin
        feed("witness.hex");
        repeat (900) @(negedge rx);
      end
      if ($test$plusargs("mixed"))
        $display("CMAC %0d %0d %0d %0d",server_verify,server_sign,server_polls,server_client);
    end
    $finish;
  end
  initial #3000000 $fatal(1,"timeout");
endmodule
