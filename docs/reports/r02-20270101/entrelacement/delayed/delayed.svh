// SPDX-License-Identifier: Apache-2.0
// Reuse the calendar fixture's phase settings and natural LI command.
// Input 0 is classic. 1 repeats T2. 2 presents T2 in the origin field.
    for (integer n=0;n<3;n++) begin
      if (n==1 && !quick) repeat (25000000-words-1) @(negedge rx);
      if (n==1 && quick) repeat (2400) @(negedge rx);
      if (n==2) repeat (3200) @(negedge rx);
      @(negedge rx);
      for (integer j=0;j<words;j++) begin
        symbol=feed[j+words*n]; @(negedge rx);
      end
      symbol=0;
    end
    repeat(2500) @(posedge rx);
    if (paused || decisions!=3 || !captured || (!quick && (!opened || !tag || !applied)))
      $fatal(1,"incomplete run");
    $display("RESULT %0d %0d %0d %0d %0d",quick,applied,tag,opened,decisions);
    $finish;
  end
  initial begin #1010000000; $fatal(1,"timeout"); end
  `define STORE dut.core.tx_path.store
  `define SERVER dut.core.server
  reg captured=0;
  integer decisions=0;
  always @(posedge clk) if (!rst) begin
    if (dut.core.step_en) begin
      if (applied || dut.core.step!=-(96'd1<<64)) $fatal(1,"unexpected step");
      applied=$time;
    end
    if (`STORE.sfd_e && `STORE.cookie_head[63:0]!=0) begin
      $display("CAP %0d %h %h",$time,`STORE.cookie_head,`STORE.capv);
      if (!captured) begin
        captured=1;
        if (!quick) paused=1;
      end
    end
    if (`STORE.reject_w && !`STORE.expire) $display("MUTE %0d %h",$time,`STORE.cookie_head);
    if (`STORE.ok_e || `STORE.bad_e)
      $display("RET %0d %h %b",$time,`STORE.cookie_head,`STORE.ok_e);
    if (paused && decisions>=2) begin
      $display("RESUME %0d",$time);
      paused=0;
    end
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.time_rw[15:0]==2 && !tag) tag=$time;
    if (tag && !`SERVER.tx_guard && !opened) opened=$time;
    if (`SERVER.done && `SERVER.go_n) begin
      decisions++;
      $display("XL %0d %h %h %b %b %b %b",$time,`SERVER.xl_lookup,`SERVER.origin,
        `SERVER.fresh,`SERVER.main_hit,`SERVER.old_hit,`SERVER.cache_ok);
    end
    if (`SERVER.send_o && `SERVER.o_last)
      $display("END %0d %b %b %b",$time,`SERVER.save_ctx,`SERVER.stamp_alias,`SERVER.monotonic);
    if (dut.core.rx_path.data.full) $fatal(1,"RX full");
  end
