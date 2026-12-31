// SPDX-License-Identifier: Apache-2.0
// Compare actual discipline engines, including the filter, all the way
// through the servo and state outputs. See tools/mixed/check_selected.sh.
`timescale 1ns/1ps
module selected_flow_tb;
  reg clk = 0, rst = 1;
  always #20 clk = !clk;
  reg [7:0] poll = 6;
  reg [95:0] now = 0;
  reg [379:0] sample_data = 0;
  reg sample_valid = 0, miss_valid = 0;
  reg [18:0] miss_data = 0;
  wire sample_a, sample_b, miss_a, miss_b;
  wire [329:0] out_a, out_b;

  reference_engine ref_dut(
    rst, clk, rst, now, 8'he8, poll, sample_data, sample_valid, sample_a,
    miss_data, miss_valid, miss_a, out_a[329], out_a[328:321], out_a[320:289],
    out_a[288:257], out_a[256:193], out_a[192:161], out_a[160:129],
    out_a[128:97], out_a[96:1], out_a[0]
  );
  arty_top_core_sync_engine dut(
    rst, clk, rst, now, 8'he8, poll, sample_data, sample_valid, sample_b,
    miss_data, miss_valid, miss_b, out_b[329], out_b[328:321], out_b[320:289],
    out_b[288:257], out_b[256:193], out_b[192:161], out_b[160:129],
    out_b[128:97], out_b[96:1], out_b[0]
  );

  integer cycles = 0, selected = 0, consumed = 0, good = 0;
  integer steps = 0, busy = 0, last_sel = -1000, min_gap = 1000;
  reg [1:0] pending = 0;
  always @(posedge clk) begin
    cycles = cycles + 1;
    if (cycles > 400000) $fatal(1, "discipline timeout");
    if (rst) begin
      pending <= 0;
      last_sel = -1000;
    end else begin
      if ({sample_a, miss_a, out_a} !== {sample_b, miss_b, out_b})
        $fatal(1, "discipline output mismatch at cycle %0d", cycles);
      if ({ref_dut.sel_tx_valid, ref_dut.sel_rx_valid, ref_dut.sel_rx_data,
           ref_dut.sv_rx_valid, ref_dut.sv_rx_data, ref_dut.ss_rx_valid, ref_dut.ss_rx_data}
          !== {dut.sel_tx_valid, dut.sel_rx_valid, dut.sel_rx_data,
               dut.sv_rx_valid, dut.sv_rx_data, dut.ss_rx_valid, dut.ss_rx_data})
        $fatal(1, "Selected data or cycle mismatch at cycle %0d", cycles);
      pending <= {pending[0], dut.sel_tx_valid};
      if ({dut.sel_rx_valid, dut.sv_rx_valid, dut.ss_rx_valid}
          !== {pending[0], pending[1], pending[1]})
        $fatal(1, "unexpected latency through fork");
      if (dut.sel_tx_valid) begin
        if (cycles - last_sel < min_gap) min_gap = cycles - last_sel;
        last_sel = cycles;
        selected = selected + 1;
      end
      if (dut.sv_rx_valid) begin
        if (!dut.sv_rx_ready || !dut.ss_rx_ready) $fatal(1, "reader stalled");
        consumed = consumed + 1;
        if (dut.sv_rx_data[492]) good = good + 1;
      end
      if (out_b[0]) steps = steps + 1;
      if (dut.servo.ph != 0) busy = busy + 1;
    end
  end

  integer i, round;
  reg [63:0] offset;
  initial begin
    repeat (3) @(negedge clk);
    // Reset while each of the two pipeline stages contains a word.
    for (round = 0; round < 2; round = round + 1) begin
      rst = 0;
      miss_valid = 1;
      do @(posedge clk); while (!miss_b);
      @(negedge clk);
      miss_valid = 0;
      wait (dut.sel_rx_valid);
      @(negedge clk);
      if (round == 1) @(negedge clk);
      rst = 1;
      repeat (3) @(negedge clk);
    end
    for (round = 0; round < 3; round = round + 1) begin
      rst = 0;
      poll = round == 0 ? 4 : round == 1 ? 10 : 255;
      for (i = 0; i < 144; i = i + 1) begin
        now = {32'd100000 + i, 32'h12345678, 16'd0, 16'h4005};
        offset = round == 2 ? 64'h100000000 : 64'd100000 + i;
        sample_data = {16'h4005, i[1:0], offset, 64'd4000000, 64'd512, now[95:32],
                       8'd1, 2'b00, 32'h47505300, 32'd0, 32'd20};
        miss_data = {i == 112, i < 8 ? 16'd0 : 16'h4005, i[1:0]};
        miss_valid = i < 8 || i >= 112 || i % 19 == 18;
        sample_valid = !miss_valid;
        do @(posedge clk); while (!(miss_b || sample_b));
        @(negedge clk);
      end
      sample_valid = 0;
      miss_valid = 0;
      repeat (3000) @(negedge clk);
      rst = 1;
      repeat (3) @(negedge clk);
    end
    if (consumed != 432 || selected != consumed + 2 || !good || !steps || !busy || min_gap < 168)
      $fatal(1, "coverage selected=%0d consumed=%0d good=%0d steps=%0d busy=%0d min_gap=%0d",
             selected, consumed, good, steps, busy, min_gap);
    $display("PASS: %0d cycles, %0d results, %0d usable, %0d steps, %0d busy cycles, minimum gap %0d",
             cycles, consumed, good, steps, busy, min_gap);
    $finish;
  end
endmodule
