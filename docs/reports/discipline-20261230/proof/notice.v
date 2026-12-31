// SPDX-License-Identifier: Apache-2.0
module notice_formal(input clk_sync, input rst_sync, input rst,
    input [508:0] sv_rx_data, input sv_rx_valid, input [7:0] poll_log2,
    input [95:0] time_rw, input [7:0] raw_stratum,
    input [1:0] leap, clock_li, input [31:0] boundary);
  wire [15:0] leaps_tx_data, leaps_rx_data;
  wire leaps_tx_valid, leaps_tx_ready, leaps_rx_valid, leaps_rx_ready;
  wire [31:0] trim;
  wire [95:0] step, servo_step;
  wire [7:0] stratum;
  wire [63:0] corrected;
  wire [2:0] state_o;
  wire servo_pulse, sv_rx_ready, ssync, step_en;
  // INSERT_INSTANCES

  // Every command other than the servo's own acquisition pulse sends
  // exactly one message to the servo for the next edge, through reset.
  reg expected = 0;
  reg [15:0] saved = 0;
  wire issued = step_en && !servo_pulse;
  always @(posedge clk_sync) begin
    expected <= !rst_sync && issued;
    saved <= time_rw[15:0];
    if (!rst_sync) begin
      assert (!servo_pulse || step_en);
      assert (leaps_tx_valid == issued);
      if (issued) begin
        assert (leaps_tx_ready && leaps_tx_data == time_rw[15:0]);
        assert (step == (96'b1 << 64) || step == -(96'b1 << 64));
      end
      assert (leaps_rx_valid == expected);
      if (expected) begin
        assert (leaps_rx_ready && leaps_rx_data == saved);
        assert (!ssync);
      end
      cover (expected && saved != 0 && !sv_rx_ready && sv_rx_valid);
    end
  end
endmodule
