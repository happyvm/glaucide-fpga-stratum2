// SPDX-License-Identifier: Apache-2.0
// Related 100/50 MHz clocks and a common reset, as on the split-clock Arty.
// The producer holds its registered head until the bridge acknowledges it.
module event_formal;
  reg [4:0] ticks = 0;
  always @($global_clock) if (ticks != 31) ticks <= ticks + 1;

  reg clk = 0, clk_net = 0;
  reg phase = 0;
  always @($global_clock) begin
    clk <= !clk;
    phase <= !phase;
    if (phase) clk_net <= !clk_net;
  end
  // Both domains observe reset. Their synchronized releases may occur in
  // either order, as the board's related clocks leave reset independently.
  (* anyconst *) wire release_net_first;
  wire rst_fast = ticks < (release_net_first ? 12 : 8);
  wire rst_net = ticks < (release_net_first ? 8 : 12);

  (* anyseq *) wire next_valid;
  (* anyseq *) wire [139:0] next_data;
  (* anyseq *) wire out_ready;
  reg inp_valid = 0;
  reg [139:0] inp_data = 0;
  wire inp_ready, out_valid;
  wire [139:0] out_data;
  arty_top_core_stamp_tx_cross dut (
    .clk(clk), .rst(rst_fast), .clk_net(clk_net), .rst_net(rst_net),
    .inp_data(inp_data), .inp_valid(inp_valid), .inp_ready(inp_ready),
    .out_data(out_data), .out_valid(out_valid), .out_ready(out_ready)
  );

  // Modulo-eight counts are sufficient because at most one delivered event
  // can await its source acknowledgement. No readiness assumption is made.
  reg [2:0] retired = 0;
  reg [2:0] delivered = 0;
  always @(posedge clk) begin
    if (rst_fast) begin
      inp_valid <= 0;
      inp_data <= 0;
      retired <= 0;
    end else begin
      if (!inp_valid || inp_ready) begin
        inp_valid <= next_valid;
        inp_data <= next_data;
      end
      if (inp_ready && inp_valid) begin
        assert(delivered == retired + 3'd1);
        retired <= retired + 1;
      end
    end
  end

  always @(posedge clk_net) begin
    if (rst_net) delivered <= 0;
    else if (out_valid && out_ready) begin
      assert(inp_valid);
      assert(out_data == inp_data);
      assert(delivered == retired);
      delivered <= delivered + 1;
    end
  end

  always @($global_clock) if (!rst_fast && !rst_net) begin
    assert(delivered == retired || delivered == retired + 3'd1);
    cover(retired == 3 && delivered == 3);
  end
endmodule
