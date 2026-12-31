// SPDX-License-Identifier: Apache-2.0
// Observe the exported snapshot, without reading the DUT's internal register.
module epoch_counter(input clk, rst, stepped, input [95:0] time_rw);
  wire [95:0] snapshot;
  arty_top_core_epoch_time dut(.clk(clk), .rst(rst), .time_rw(time_rw),
                               .stepped(stepped), .snapshot(snapshot));
  reg [1:0] previous = 0, before_step = 0;
  reg have_step = 0, adjacent = 0;
  always @(posedge clk) begin
    if (rst) begin
      previous <= 0;
      before_step <= 0;
      have_step <= 0;
      adjacent <= 0;
    end else begin
      assert (snapshot[95:2] == time_rw[95:2]);
      assert (snapshot[1:0] == previous + {1'b0, stepped});
      if (stepped && have_step) begin
        // Two consecutive events, with any number of idle clocks in between.
        assert ((snapshot[1:0] ^ before_step) == 2'b10);
        cover (adjacent && before_step == 3 && snapshot[1:0] == 1);
        cover (!adjacent && before_step == 0 && snapshot[1:0] == 2);
      end
      if (stepped) begin
        before_step <= previous;
        have_step <= 1;
      end
      previous <= snapshot[1:0];
      adjacent <= stepped;
    end
  end
endmodule
