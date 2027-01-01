// SPDX-License-Identifier: Apache-2.0
// Local pins only. Use the actual arrays and the configured quota.
// Synthetic hash input. No output data or addresses exported.
module tb;
  reg clk=0, reset=1;
  reg [15:0] epoch=0;
  reg [63:0] tick=64'd100 << 32;
  integer seq=0, cycle=0, pos=0;
  reg [5:0] seen=0;
  wire [31:0] word_in= pos==0 ? (seq==0 ? 32'h24000600 : 32'h23000600)
                              : pos==11 ? 32'd100 : 0;
  wire [432:0] meta={1'b0,128'd2,128'd3,16'd50000,16'd123,16'd48,48'd0,tick,epoch};
  wire mr,rr;
  arty_top_core_server dut(
      .clk_net(clk),.rst_net(reset),.rst(reset),
      .meta4_data(meta),.meta4_valid(1'b1),.meta4_ready(mr),
      .req4_data({word_in,4'hf,pos==11,1'b0}),.req4_valid(1'b1),.req4_ready(rr),
      .meta6_valid(1'b0),.req6_valid(1'b0),.meta6_data(433'd0),.req6_data(38'd0),
      .time_rw({tick,16'd0,epoch}),.synced(1'b1),.stratum(8'd2),
      .ref_id(32'd0),.ref_id6(32'd0),.ref_ts(64'd1),.root_delay(32'd0),.root_disp(32'd0),
      .precision(8'hec),.tx_latency(64'd0),.rate_limit(16'd8),.kod_enable(1'b1),
      .hash_key(64'd1),.leak(16'd4096),.tx_stamp(128'd0),.stamp_tag(12'd0),
      .reply_meta_ready(1'b1),.reply_ready(1'b1));
  always @(posedge clk) if (!reset) begin
    tick <= tick + 86;
    if (rr) pos <= pos==11 ? 0 : pos+1;
    if (dut.done) begin
      if (seq==1) epoch <= epoch+1;
      seq <= seq+1;
    end
    if (seq==3 && dut.send_m) epoch <= epoch+1;
    seen <= seen | {dut.done && dut.go_n && dut.leaked, dut.done && dut.go_n && dut.allowed,
                    dut.done && dut.go_k, dut.done && !dut.go, dut.cancel_m, dut.send_o && dut.abort};
  end
  initial begin
    for (cycle=0;cycle<15000 && seen!==6'h3f;cycle=cycle+1) begin
      #1 clk=1; #1 clk=0; reset=0;
    end
    if (seen!==6'h3f) $fatal(1,"incomplete witnesses %b",seen);
    $display("PASS server witnesses %b after %0d decisions",seen,seq);
  end
endmodule
