// SPDX-License-Identifier: Apache-2.0
// Local sanity checks. Constrain the setback only at its observation edge.
// These cuts exercise the server in isolation, not the cadence of the servo.
reg [31:0] prev_sec;
reg early=0, late_jump=0;
wire back5=clock_step && !sync && prev_sec-time_rw[95:64]==32'd5;
always @(posedge clk_net) begin
  prev_sec<=time_rw[95:64];
  if (rst_net || send_m) begin
    early<=0;
    late_jump<=0;
  end else if (active_r && back5) begin
    if (send_o && at40) early<=1;
    if (accepted40 && !send_o) late_jump<=1;
  end
  if (!rst_net && flight && !flight_kod) begin
    cover(flight_locked && back5 && cancel_m && reply_meta_ready);
    if (send_o && o_last) begin
      cover(flight_locked && early && abort);
      cover(flight_locked && late_jump && !abort && !save_ctx);
      cover(!flight_locked && sync && !abort && !save_ctx);
      cover(flight_locked && lock_lost && sync && !crossed && !abort && !save_ctx);
    end
  end
end

// Guide just one clear IPv4 NTPv4 request. Let the solver pick the step,
// lock changes and stalls. These constraints are absent from both inductions.
reg [5:0] beat=0;
(* anyconst *) reg [5:0] setback;
wire [31:0] data_in = beat==1 ? 32'h23000600 : beat==11 ? 32'd6999 : 0;
always @(posedge clk_net) begin
  beat<=beat+1;
  assume(!rst_net && !rst && !meta6_valid && !req6_valid);
  assume(meta4_valid==(beat==0));
  assume(meta4_data[175:160]==16'd49152 && meta4_data[143:128]==16'd48);
  assume(meta4_data[79:0]=={32'd7000,32'd0,16'd0});
  assume(req4_valid==(beat>=1 && beat<=12));
  assume(req4_data=={data_in,4'hf,beat==12,1'b0});
  assume(rate_limit==0 && stratum==(synced ? 8'd2 : 8'd16));
  assume(time_rw[95:64]==(beat<setback ? 32'd7000 : 32'd6995));
  assume(time_rw[63:32]==86*beat);
  assume(epoch==(beat<setback ? 16'd0 : 16'd1));
  assume(tx_latency==64'd12345);
end
