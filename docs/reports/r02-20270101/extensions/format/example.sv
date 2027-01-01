// SPDX-License-Identifier: Apache-2.0
// Observe the decision immediately after the final transfer, before admission.
module example;
  reg clk = 0, reset = 1, v6 = 0, meta = 0, data = 0;
  reg [15:0] size;
  reg [37:0] word;
  wire [432:0] metadata = {257'b0, 16'd41000, 16'd123, size, 128'b0};
  wire m4, m6, r4, r6;
  arty_top_core_server dut (
    .clk_net(clk), .rst_net(reset), .rst(reset),
    .meta4_data(metadata), .meta4_valid(meta && !v6), .meta4_ready(m4),
    .meta6_data(metadata), .meta6_valid(meta && v6), .meta6_ready(m6),
    .req4_data(word), .req4_valid(data && !v6), .req4_ready(r4),
    .req6_data(word), .req6_valid(data && v6), .req6_ready(r6),
    .time_rw(96'd0), .synced(1'b1), .stratum(8'd2), .ref_id(32'd0), .ref_id6(32'd0),
    .ref_ts(64'd0), .root_delay(32'd0), .root_disp(32'd0), .precision(8'd0),
    .tx_latency(64'd0), .rate_limit(16'd0), .kod_enable(1'b0), .hash_key(64'd0),
    .leak(16'd0), .tx_stamp(128'd0), .stamp_tag(12'd0),
    .reply_meta_ready(1'b1), .reply_ready(1'b1)
  );
  task tick;
    begin
      #1 clk = 1;
      #1 clk = 0;
    end
  endtask
  task request(input is6, input [15:0] bytes);
    integer i;
    reg [31:0] payload;
    begin
      reset = 1;
      tick();
      reset = 0;
      v6 = is6;
      size = bytes;
      meta = 1;
      #1;
      if ({m6,m4} !== {v6,!v6}) $fatal(1,"metadata");
      tick();
      meta = 0;
      data = 1;
      for (i = 0; i < bytes; i = i+4) begin
        payload = i == 0 ? 32'h23000600 : i == 48 ? 32'h2005001c : 0;
        word = {payload, 4'hf, i+4 == bytes, 1'b0};
        #1;
        if ({r6,r4} !== {v6,!v6}) $fatal(1,"transfer at %0d", i);
        tick();
      end
      data = 0;
      #1;
      if ({dut.sel6,dut.valid,dut.signed_w} !== {v6,2'b10}) $fatal(1,"header");
      if (bytes == 48 ? dut.is_wait !== 1 : dut.is_idle !== 1) $fatal(1,"dispatch");
      $display("IPv%0d %0d %s", v6 ? 6 : 4, size, dut.is_wait ? "WAIT" : "IDLE");
    end
  endtask
  initial begin
    request(0,48);
    request(1,48);
    request(0,76);
    request(1,76);
  end
endmodule
