// SPDX-License-Identifier: Apache-2.0
// Standalone port-level replay of the SyncState instance emitted by top_gen.
`timescale 1ns/1ps
module replay;
  reg clk = 0, rst = 1, send = 0, locked = 1;
  reg [493:0] selection = 0;
  reg [63:0] t, base;
  reg epoch;
  wire synced, ready;
  wire [1:0] li;
  wire [7:0] stratum;
  wire [31:0] refid;
  integer mode, vote, i, mixed, failures = 0;
  // Alternative boundary stimulus: integer approximation of 40 ns in Q32.
  integer stride;
  always #20 clk = ~clk;
  arty_top_core_sync_engine_state dut (
    .rst_sync(rst), .clk_sync(clk), .rst(rst),
    .sel_data(selection), .sel_valid(send), .sel_ready(ready),
    .time_rw({t,31'b0,epoch}), .servo_synced(locked), .corrected_at(base),
    .precision(8'he8), .peer_ref0(32'hc0000263), .peer_ref1(32'hb70a6091),
    .peer_ref2(32'h11111111), .peer_ref3(32'h22222222),
    .synced(synced), .stratum(stratum), .leap(li), .ref_id(refid)
  );

  task push(input bit usable, input bit peer, input [1:0] warning);
    begin
      selection = 0;
      selection[493] = epoch;
      if (usable) begin
        selection[492] = 1;
        selection[491:490] = {1'b0,peer};
        selection[297:290] = 1;
        selection[289:288] = warning;
        selection[63:0] = base;
      end
      send = 1;
      @(posedge clk);
      if (ready !== 1) $fatal(1,"selection not accepted");
      @(negedge clk);
      send = 0;
    end
  endtask

  // 0 change peer and LI, 1 expire grace, 2 lose lock in grace,
  // 3 and 4 repeat modes 1 and 2 without a pending selection loss.
  initial begin
    stride = $test$plusargs("advance") ? 172 : 0;
    for (vote = 1; vote <= 2; vote = vote + 1) begin
      for (mode = 0; mode <= 4; mode = mode + 1) begin
        epoch = (vote == 2);
        base = {(mode == 0 ? 32'd3158351999 : 32'd1963903),32'd0};
        t = base;
        locked = 1;
        rst = 1;
        repeat (3) @(negedge clk);
        rst = 0;
        push(1,0,mode == 0 ? 0 : vote);
        repeat (40) @(negedge clk);
        if (mode == 1 || mode == 2) push(0,0,0);
        if (mode != 0) t = base + 64'd429496728 - 7 * stride;
        for (i = 0; i < 8; i = i + 1) begin
          if (i != 0 && mode != 0) t = t + stride;
          @(negedge clk);
        end
        if ({synced,stratum,refid} !== {1'b1,8'd2,32'hc0000263}
            || li !== (mode == 0 ? 2'b00 : vote[1:0])) $fatal(1,"bad initial state");
        if (mode == 0) push(1,1,vote);
        else begin
          if (mode == 1 || mode == 3) t = t + (stride == 0 ? 1 : stride);
          else locked = 0;
          @(negedge clk);
        end
        mixed = 0;
        for (i = 0; i < 8; i = i + 1) begin
          if ((^{synced,stratum,refid,li}) === 1'bx) $fatal(1,"unknown output");
          $display("SAMPLE %0d %0d %0d %0d %0d %h %0d",vote,mode,i,synced,stratum,refid,li);
          if (mode == 0) begin
            if (!(synced && stratum == 2 &&
                  ((refid == 32'hc0000263 && li == 0) ||
                   (refid == 32'hb70a6091 && li == vote)))) mixed = mixed + 1;
          end else if (!((synced && stratum == 2 && li == vote && refid == 32'hc0000263)
                       || (mode != 3 && !synced && stratum == 16 && li == 3 &&
                           refid == 32'hc0000263))) mixed = mixed + 1;
          if (mode != 0) t = t + stride;
          @(negedge clk);
        end
        if (mode == 0 && !(synced && stratum == 2 && li == vote && refid == 32'hb70a6091))
          $fatal(1,"bad final selection");
        if (mode != 0 && mode != 3 && (synced || stratum != 16 || li != 3))
          $fatal(1,"missing alarm");
        $display("CASE %0d %0d %0d",vote,mode,mixed);
        if (mixed != 0) failures = failures + 1;
      end
    end
    if (failures != 0) $fatal(1,"%0d non-atomic transitions", failures);
    $finish;
  end
endmodule
