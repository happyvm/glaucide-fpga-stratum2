// SPDX-License-Identifier: Apache-2.0
// SYS-only rotation test. Synthetic Ethernet words carry real offsets,
// modes and lengths. The 1024-word RAM's full signal is bypassed to reach
// all 64 cookie slots at once. No TX, CRC or authentication check here.
module rotate;
  reg clk = 0, rst = 1, send = 0, bad = 0, good = 0, event_sfd = 0;
  reg [37:0] beat = 0;
  reg [95:0] systime = 0;
  reg [17:0] baseline = 0, delta = 0;
  wire ready, delivered;
  wire [139:0] receipt;
  arty_top_core_tx_path_store dut (
    .clk(clk), .rst(rst), .clk_tx(1'b0), .rst_tx(1'b0),
    .frames_valid(send), .frames_ready(ready), .frames_data(beat),
    .time_rw(systime), .sfd(1'b0), .underrun(1'b0),
    .stamps_valid(delivered), .stamps_data(receipt),
    .stamps_ready(1'b1), .tx_frames_ready(1'b0)
  );
  task cycle;
    begin #2 clk = 1; #2 clk = 0; #2; end
  endtask
  function [63:0] t2(input integer x);
    t2 = {16'h5678 ^ x[15:0], x, 16'h9876 + x[15:0]};
  endfunction
  function [63:0] t3(input integer x);
    t3 = x[4] ? {16'habcd + x[15:0], ~x, 16'h3456 ^ x[15:0]} :
         (x[3] ? 64'hffffffffffffffff - x : 64'd1 + x);
  endfunction
  function [17:0] lag0(input integer x);
    lag0 = 18'h3ffef + 18'd37 * x[17:0];
  endfunction
  task frame(input integer serial, input integer abort_frame);
    integer k, start, last;
    reg [63:0] a, b;
    reg [31:0] data;
    begin
      a = t2(serial);
      b = t3(serial);
      start = serial[0] ? 15 : 10;
      last = start + (serial[1] ? 18 : 13);
      send = 1;
      for (k = 0; k <= last; k = k + 1) begin
        data = 0;
        baseline = lag0(serial) + k;
        if (k == 3) data[31:16] = serial[0] ? 16'h86dd : 16'h0800;
        if (k == 5) data = serial[0] ? 32'h11000000 : 32'd17;
        if (k == start - 2) data[15:0] = 123;
        if (k == start - 1) data[15:0] = serial[1] ? 76 : 56;
        if (k == start) data[15:0] = 16'h2402;
        if (k == start + 8) data[15:0] = a[63:48];
        if (k == start + 9) data = a[47:16];
        if (k == start + 10) data = {a[15:0], b[63:48]};
        if (k == start + 11) data = b[47:16];
        if (k == start + 12) data[31:16] = b[15:0];
        if (k == last) data = {16'h55aa,15'b0,~serial[2]};
        beat = {data, k == last ? 4'hc : 4'hf, k == last, k == last && abort_frame != 0};
        #1;
        if (ready !== 1 || dut.commit !== (k == last && abort_frame == 0))
          $fatal(1,"commit %d word %d",serial,k);
        cycle;
      end
      send = 0;
    end
  endtask
  integer i, missing = 0, confirmed = 0;
  reg [63:0] offset;
  reg reject_expected;
  initial begin
    force dut.full = 0;
    force dut.anchor = baseline;
    force dut.bad_e = bad;
    force dut.ok_e = good;
    force dut.sfd_e = event_sfd;
    force dut.quarantine = 0;
    force dut.drift = delta;
    cycle;
    rst = 0;
    for (i = 0; i < 64; i = i+1) frame(i,0);
    // Full cookie ring blocks commit, but accepts the terminal error.
    send = 1;
    beat = {32'h1,4'hc,2'b10};
    #1;
    if (ready !== 0 || dut.commit !== 0) $fatal(1,"full");
    beat[0] = 1;
    #1;
    if (ready !== 1 || dut.rewind !== 1) $fatal(1,"rewind");
    cycle;
    send = 0;
    for (i = 0; i < 192; i = i+1) begin
      cycle;
      if (dut.cookie_rd !== i[6:0] || dut.cookie_head[63:0] !== t2(i) ||
          dut.lag_head !== lag0(i) || dut.target_head !== {~i[2],t3(i)-64'd343})
        $fatal(1,"head %d",i);
      offset = i[5] ? 64'd430 : 64'd429;
      systime[95:32] = t3(i) + 64'd86 + (i[6] ? -offset : offset);
      delta = i[5] ? 8 : 9;
      reject_expected = i[2] ^ i[5];
      event_sfd = 1;
      #1;
      if (dut.reject_w !== reject_expected) $fatal(1,"SFD %d",i);
      cycle;
      event_sfd = 0;
      if (dut.expire !== reject_expected) $fatal(1,"expiry %d",i);
      good = !reject_expected;
      bad = reject_expected;
      cycle;
      good = 0;
      bad = 0;
      if (delivered !== !reject_expected) $fatal(1,"confirmation %d",i);
      if (!reject_expected) begin
        if (receipt[127:0] !== {t2(i),systime[95:32]-64'd86}) $fatal(1,"receipt %d",i);
        confirmed = confirmed + 1;
      end else missing = missing + 1;
      cycle;
      if (delivered !== 0) $fatal(1,"duplicate %d",i);
      if (i < 128) begin
        if (i % 16 == 0) frame(255-i,1);
        frame(i+64,0);
      end
    end
    if (dut.depth !== 0 || dut.cookie_wr !== 64 || dut.cookie_rd !== 64)
      $fatal(1,"undrained");
    $display("rotate PASS commits=192 reads=192 confirmed=%0d rejected=%0d aborts=9 blocked_full=1",confirmed,missing);
    $finish;
  end
endmodule
