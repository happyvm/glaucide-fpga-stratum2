// SPDX-License-Identifier: Apache-2.0
// Standalone port-level replay of the SyncState instance emitted by top_gen.
`timescale 1ns/1ps
module midnight;
  reg clk = 0, rst = 1, send = 0, locked = 1;
  reg [493:0] selection = 0;
  reg [63:0] t, base;
  reg epoch;
  wire synced, ready;
  wire [1:0] li;
  wire [7:0] stratum;
  wire [31:0] refid;
  integer mode, vote, i, month;
  reg [31:0] boundary;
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

  initial begin
    epoch = 0;
    for (month = 0; month < 3; month = month + 1) begin
      case (month)
        0: boundary = 32'd3158352000; // 2000-02-01
        1: boundary = 32'd1963904;    // 2036-03-01
        2: boundary = 32'd2021563904; // 2100-03-01
      endcase
      for (vote = 1; vote <= 2; vote = vote + 1) begin
        for (mode = 0; mode <= 1; mode = mode + 1) begin
          base = {boundary,32'b0} - (mode == 0 ? (64'd86400 << 32) : 0) - 172;
          t = base;
          rst = 1;
          repeat (3) @(negedge clk);
          rst = 0;
          push(1,0,vote);
          repeat (40) @(negedge clk);
          if (li !== (mode == 0 ? 2'b00 : vote[1:0])) $fatal(1,"initial LI");
          $write("%s %0d %0d ", mode == 0 ? "OPEN " : "CLOSE", boundary, vote);
          for (i = 0; i < 24; i = i + 1) begin
            t = t + 172;
            @(negedge clk);
            if ({synced,stratum,refid} !== {1'b1,8'd2,32'hc0000263} ||
                (^li) === 1'bx) $fatal(1,"bad status");
            $write("%0d",li);
          end
          $display("");
          if (li !== (mode == 0 ? vote[1:0] : 2'b00)) $fatal(1,"final LI");
        end
      end
    end
    $finish;
  end
endmodule
