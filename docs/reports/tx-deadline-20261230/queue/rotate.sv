// SPDX-License-Identifier: Apache-2.0
// Exercise all physical slots of the generated SYS path over 192 commits.
module rotate;
  reg clk = 0, rst = 1, send = 0, pop = 0;
  reg [31:0] serial = 0;
  wire [75:0] label_in = {44'h123abcd9876, serial};
  wire [17:0] lag_in = 18'h3ffef + 18'd37 * serial[17:0];
  wire ready;
  arty_top_core_tx_path_store dut (
    .clk(clk), .rst(rst), .clk_tx(1'b0), .rst_tx(1'b0),
    .frames_valid(send), .frames_ready(ready), .frames_data(38'h3e),
    .time_rw(96'd0), .sfd(1'b0), .underrun(1'b0),
    .stamps_ready(1'b1), .tx_frames_ready(1'b0)
  );
  task cycle;
    begin #2 clk = 1; #2 clk = 0; #2; end
  endtask
  integer i;
  initial begin
    // Only storage and head selection are exercised. One accepted word
    // represents a full frame and an externally scheduled bad_e retires it.
    force dut.cookie_data = label_in;
    force dut.anchor = lag_in;
    force dut.bad_e = pop;
    force dut.ok_e = 0;
    force dut.sfd_e = 0;
    force dut.quarantine = 0;
    cycle;
    rst = 0;
    send = 1;
    for (i = 0; i < 64; i = i+1) begin
      serial = i;
      #1;
      if (ready !== 1 || dut.commit !== 1) $fatal(1,"fill %d",i);
      cycle;
    end
    for (i = 0; i < 192; i = i+1) begin
      send = 0;
      pop = 0;
      cycle;
      if (dut.cookie_rd !== i[6:0] || dut.cookie_head !== {44'h123abcd9876,i[31:0]} ||
          dut.lag_head !== (18'h3ffef + 18'd37 * i[17:0])) $fatal(1,"read %d",i);
      pop = 1;
      send = i <= 128;
      serial = i == 0 ? 64 : i + 63;
      #1;
      if (dut.cookie_full !== (i == 0) || ready !== (send && i != 0) ||
          dut.commit !== (send && i != 0)) $fatal(1,"overlap %d",i);
      cycle;
    end
    pop = 0;
    #1;
    if (dut.depth !== 0 || dut.cookie_wr !== 64 || dut.cookie_rd !== 64)
      $fatal(1,"undrained");
    $display("rotate PASS commits=192 reads=192 overlap=128 blocked_full=1");
    $finish;
  end
endmodule
