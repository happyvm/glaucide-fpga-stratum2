// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module path_tb;
  integer cycle = 0, words, i, scenario, family, sent, received, pauses, guard;
  integer ended, descriptors, stalls;
  reg clk = 0, reset = 1, meta = 0, offer = 0, allow_client = 0;
  reg [7:0] stratum = 2;
  reg [432:0] metadata;
  reg [37:0] payload, expected [0:16];
  reg [31:0] request [0:67];
  reg [31:0] ports;
  reg [95:0] now = 96'd100 << 64;
  reg finished = 0, grant = 0, release_prior = 0;
  wire header_ready = cycle % 9 == 0;
  wire data_ready = cycle % 4 == 2;
  wire invariant;
  path dut(
    .clk_net(clk), .rst_net(reset), .rst(reset), .invariant(invariant),
    .time_rw({now[95:16],16'd0}), .stratum(stratum), .synced(1'b1),
    .rate_limit(16'd100), .route_tie4(1'b1), .finished(finished || release_prior), .arp_grant(grant),
    .s4m_rx_valid(meta && family==4), .s6m_rx_valid(meta && family==6),
    .s4m_rx_data(metadata), .s6m_rx_data(metadata),
    .s4p_rx_valid(offer && family==4), .s6p_rx_valid(offer && family==6),
    .s4p_rx_data(payload), .s6p_rx_data(payload),
    .lk_tx_ready(allow_client), .lr_rx_valid(allow_client),
    .lr_rx_data({1'b1,48'h020000000001}),
    .ut4r_tx_ready(header_ready), .ut6r_tx_ready(header_ready),
    .ut4p_tx_ready(data_ready), .ut6p_tx_ready(data_ready),
    @QUIET@
  );
  wire start_ip = dut.ut4r_tx_valid || dut.ut6r_tx_valid;
  wire [15:0] ip_length = family==4 ? dut.ut4r_tx_data[15:0] : dut.ut6r_tx_data[23:8];
  wire output_word = dut.ut4p_tx_valid || dut.ut6p_tx_valid;
  wire [37:0] result = family==4 ? dut.ut4p_tx_data : dut.ut6p_tx_data;
  always @(posedge clk) begin
    if (invariant !== 1) $fatal(1,"invariant scenario %0d cycle %0d",scenario,cycle);
    finished <= 0;
    if (reset) begin
      sent = 0;
      received = 0;
      descriptors = 0;
      ended = 0;
      pauses = 0;
      stalls = 0;
    end else begin
      if (dut.signing) pauses = pauses + 1;
      if (dut.rm_open || dut.cq4_open) begin
        if ((scenario==0) !== dut.cq4_open || descriptors || ended) $fatal(1,"source");
        if (dut.rm_open && dut.rm_tx_data[352] !== (family==6)) $fatal(1,"source family");
        ports = dut.rm_open ? dut.rm_tx_data[47:16] : dut.cq4_tx_data[47:16];
        descriptors = descriptors + 1;
      end
      if (dut.rm_word || dut.cq4_word) begin
        if (sent>=words || descriptors!=1) $fatal(1,"excess words");
        expected[sent] = dut.rm_word ? dut.rp_tx_data : dut.cy4_tx_data;
        if (^expected[sent] === 1'bx) $fatal(1,"unknown producer word");
        sent = sent + 1;
      end
      if (start_ip) begin
        if (dut.ut4r_tx_valid !== (family==4) || dut.ut6r_tx_valid !== (family==6)
            || sent!=words || ip_length !== words*4+8 || descriptors!=1) $fatal(1,"IP length");
        descriptors = 2;
      end
      if (!data_ready && (dut.udp4_tx_st==3 || dut.udp6_tx_st==3)) stalls = stalls+1;
      if (output_word) begin
        if (descriptors!=2 || dut.ut4p_tx_valid !== (family==4) ||
            dut.ut6p_tx_valid !== (family==6)) $fatal(1,"unexpected output");
        if (received==0 && result[37:6] !== ports) $fatal(1,"ports");
        if (received==1 && result[37:22] !== words*4+8) $fatal(1,"UDP length");
        if (received>=2 && result !== expected[received-2]) $fatal(1,"payload mismatch");
        if (result[5:2] !== 15 || result[1] !== (received==words+1) ||
            result[0] !== (received==words+1 && (scenario==2 || scenario==8))) $fatal(1,"control mismatch");
        received = received + 1;
        if (result[1]) begin
          ended = ended+1;
          finished <= 1;
        end
      end
    end
  end
  task tick;
    begin
      #10 clk = 1;
      #10 clk = 0;
      cycle = cycle + 1;
      now = now + 96'h55e63b88c2;
      if (cycle>6000) $fatal(1,"timeout scenario=%0d family=%0d words=%0d sent=%0d",scenario,family,words,sent);
    end
  endtask
  task restart;
    begin
      cycle = 0;
      reset = 1;
      allow_client = 0;
      stratum = 2;
      tick(); tick();
      reset = 0;
    end
  endtask
  task inject;
    integer pos, offset;
    begin
      offset = ((family==6 ? 2 : 0) + (words==17 ? 1 : 0))*17;
      metadata = {family==6,128'd2,128'hc0a800fa,16'd49152,16'd123,
                  (words==17 ? 16'd68 : 16'd48),48'h020000000002,now[95:32],16'd0};
      meta = 1;
      #1;
      if (!(dut.s4m_rx_ready || dut.s6m_rx_ready)) $fatal(1,"metadata");
      tick();
      meta = 0;
      offer = 1;
      for (pos=0; pos<words; pos=pos+1) begin
        payload = {request[offset+pos],4'hf,pos==words-1,1'b0};
        #1;
        if (!(dut.s4p_rx_ready || dut.s6p_rx_ready)) $fatal(1,"input word");
        tick();
      end
      offer = 0;
    end
  endtask
  task run_case;
    input integer test, ip, count;
    begin
      scenario = test;
      family = ip;
      words = count;
      restart();
      if (scenario==0) allow_client = 1;
      else inject();
      case (scenario)
        2: begin
          while (sent<11) tick();
          stratum = 8'h22;
        end
        3: begin
          while (dut.server_st !== 2) tick();
          stratum = 8'h22;
          repeat (40) tick();
          if (sent || descriptors || dut.server_st !== 0) $fatal(1,"metadata not cancelled");
          stratum = 2;
          inject();
        end
        4,5: begin
          if (scenario==4) begin
            while (sent<7) tick();
          end else begin
            while (!dut.signing) tick();
            repeat (40) tick();
          end
          restart();
          inject();
        end
        6: begin
          while (received<6) tick();
          restart();
          inject();
        end
        7,8: begin
          while (dut.server_st !== 2) tick();
          grant = 1;
          tick();
          grant = 0;
          repeat (8) tick();
          if (sent!=2 || dut.rp_tx_ready !== 0 || !dut.streaming) $fatal(1,"no producer stall");
          if (scenario==8) stratum = 8'h22;
          tick();
          stratum = 2;
          repeat (4) tick();
          release_prior = 1;
          tick();
          release_prior = 0;
        end
      endcase
      while (!ended) tick();
      repeat (40) tick();
      if (sent!=words || received!=words+2 || ended!=1 || !stalls ||
          pauses!=(words==17 ? 120 : 0)) $fatal(1,"incomplete");
      $display("PASS %0d %0d %0d %0d %0d %0d",scenario,family,sent,received,pauses,stalls);
    end
  endtask
  initial begin
    $readmemh("requests.hex",request);
    run_case(0,4,12);
    for (i=4; i<=6; i=i+2) begin
      for (guard=1; guard<=8; guard=guard+1) begin
        if (guard!=5) run_case(guard,i,12);
        if (@SIGNED@) run_case(guard,i,17);
      end
    end
    $finish;
  end
endmodule
