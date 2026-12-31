// SPDX-License-Identifier: Apache-2.0
// Full-width length witnesses with interleaved backpressure on FCS input.
module length_test;
  reg clk = 0, reset = 1, send_h = 0, send_p = 0;
  reg [37:0] word = 0;
  integer steps = 0, started = 0, ended = 0, drained = 0, delayed = 0;
  integer size = 0, extra = 0;
  reg [7:0] errors = 0;
  wire ready = steps%7 >= 2 && steps%17 != 0;
  always #10 clk = ~clk;
  tails dut (
    .clk_net(clk), .rst_net(reset), .rst(reset), .reserve(1'b0),
    .b_rx_ready(ready), .mac(48'h112233445566),
    .h0_rx_valid(1'b0), .p0_rx_valid(1'b0), .h0_rx_data(64'b0), .p0_rx_data(38'b0),
    .h1_rx_valid(send_h), .p1_rx_valid(send_p), .h1_rx_data(64'h4321123456780800), .p1_rx_data(word),
    .h2_rx_valid(1'b0), .p2_rx_valid(1'b0), .h2_rx_data(64'b0), .p2_rx_data(38'b0),
    .h3_rx_valid(1'b0), .p3_rx_valid(1'b0), .h3_rx_data(64'b0), .p3_rx_data(38'b0)
  );
  task frame(input integer bytes, input bit abort);
    integer left;
    reg [3:0] keep;
    begin
      @(negedge clk);
      send_h = 1;
      @(posedge clk);
      while (!dut.h1_rx_ready) @(posedge clk);
      @(negedge clk);
      send_h = 0;
      send_p = 1;
      for (left = bytes; left > 0; left = left-4) begin
        keep = left == 1 ? 8 : left == 2 ? 12 : left == 3 ? 14 : 15;
        word = {left[31:0], keep, (left <= 4), (left <= 4 && abort)};
        @(posedge clk);
        while (!dut.p1_rx_ready) @(posedge clk);
        @(negedge clk);
      end
      send_p = 0;
    end
  endtask
  always @(posedge clk) if (!reset) begin
    steps <= steps+1;
    if (dut.header) started <= started+1;
    if (!ready && dut.b_rx_valid) delayed <= delayed+1;
    if (dut.cap_drain && dut.limit_in) begin
      if (dut.limit_out) $fatal(1,"output during drain");
      if (dut.p_rx_data[1]) drained <= drained+1;
      extra <= extra+1;
    end
    if (dut.fcs_in) begin
      size = size + dut.b_rx_data[5] + dut.b_rx_data[4] + dut.b_rx_data[3] + dut.b_rx_data[2];
      if (dut.final_in) begin
        if (ended >= started) $fatal(1,"extra end");
        case (ended)
          0,1: if (size != 1514) $fatal(1,"boundary");
          2,3,4: if (size != 1515) $fatal(1,"overrun sentinel");
          5: if (size != 20) $fatal(1,"direct abort");
          6: if (size != 21) $fatal(1,"tail abort");
          7: if (size != 18) $fatal(1,"next good frame");
          default: $fatal(1,"unexpected end");
        endcase
        $display("frame=%0d bytes=%0d err=%b",ended+1,size,dut.b_rx_data[0]);
        errors[ended] <= dut.b_rx_data[0];
        ended <= ended+1;
        size = 0;
      end
    end
    if (steps > 5000) $fatal(1,"timeout");
  end
  initial begin
    repeat(4) @(negedge clk);
    reset = 0;
    frame(1500,0);
    frame(1500,1);
    frame(1501,0);
    frame(1503,0);
    frame(1520,1);
    frame(6,1);
    frame(7,1);
    frame(4,0);
    repeat(100) @(negedge clk);
    if (started != 8 || ended != 8 || size != 0 || errors !== 8'h7e ||
        drained != 2 || extra != 6 || !delayed || dut.rank || dut.debt)
      $fatal(1,"headers=%0d ends=%0d errors=%h drain=%0d extra=%0d",started,ended,errors,drained,extra);
    $display("PASS frames=%0d drain=%0d discarded=%0d stalled=%0d",ended,drained,extra,delayed);
    $finish;
  end
endmodule
