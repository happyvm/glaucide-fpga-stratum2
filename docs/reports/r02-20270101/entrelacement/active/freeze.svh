// SPDX-License-Identifier: Apache-2.0
// Observe the output independently of the predicted timestamp register.
reg changed_m=0;
reg active_r=0, crossed=0, accepted40=0, valid40=0;
reg [15:0] start_epoch=0;
reg [4:0] count_o=0;
always @(posedge clk_net)
  if (rst_net) begin
    changed_m<=0;
    active_r<=0;
    crossed<=0;
    accepted40<=0;
    valid40<=0;
  end else begin
    if (take_m)
      changed_m<=epoch!=(pick6 ? meta6_data[15:0] : meta4_data[15:0]);
    else if (epoch!=last_epoch)
      changed_m<=1;
    assert(!changed_m || rx_stale);
    assert(!changed_m || !send_m);
    if (send_m) begin
      active_r<=1;
      start_epoch<=epoch;
      crossed<=0;
      accepted40<=0;
      valid40<=0;
      count_o<=0;
    end else if (active_r) begin
      if (clock_step) crossed<=1;
      if (send_o) begin
        count_o<=count_o+1;
        if (count_o==10) begin
          accepted40<=1;
          valid40<=!crossed && !clock_step;
        end
        if (o_last) active_r<=0;
      end
    end
    assert(!send_m || (!active_r && !clock_step && !stale));
    assert(active_r==(is_out || st==7));
    if (active_r) begin
      assert(k=={count_o,2'b00} && k<length);
      assert(accepted40==(count_o>10));
      assert(crossed || last_epoch==start_epoch);
      assert(!crossed || rx_stale);
      assert(!accepted40 || valid40 || abort_reply);
    end
    if (send_o && o_last && !abort) assert(accepted40 && valid40);
    if (save_ctx) begin
      assert(clock_ok && synced && !clock_step && !crossed);
      assert(send_o && o_last && !abort && epoch==start_epoch);
    end
  end

// Witness both sides of word 40 and a return to the initial input tag.
always @(posedge clk_net) if (!rst_net) begin
   cover(send_o && o_last && abort && crossed && !valid40);
   cover(send_o && o_last && !abort && clock_step && valid40);
   cover(send_o && o_last && crossed && !valid40 && epoch==start_epoch);
end
