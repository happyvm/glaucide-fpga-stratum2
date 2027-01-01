// SPDX-License-Identifier: Apache-2.0
// Two 90-byte frame layouts, differing only in ICMPv6 type. Backpressure
// on the final NS beat, then an NA departure and an NS departure.
module f_trial(input clk);
reg [6:0] cycle = 0;
always @(posedge clk) cycle <= cycle+1;
wire second = cycle >= 24;
wire [6:0] offset = second ? (cycle > 46 ? 22 : cycle - 24) : cycle - 1;
wire [31:0] chunk = offset == 3 ? 32'h86dd6000 :
                    offset == 4 ? 32'h00000020 :
                    offset == 5 ? 32'h3aff0000 :
                    offset == 13 ? (second ? 32'h8700 : 32'h8800) : 0;
wire [37:0] frame = {chunk,offset == 22 ? 6'h32 : 6'h3c};
arty_top_core_tx_path_store dut(
  .clk(clk), .rst(cycle == 0), .f_blocked(cycle == 46 || cycle == 47),
  .f_ok(cycle == 54 || cycle == 60), .f_bad(1'b0),
  .f_src(cycle >= 50 && cycle < 56),
  .frames_data(frame), .frames_valid(cycle >= 1 && cycle <= 48)
);
endmodule
