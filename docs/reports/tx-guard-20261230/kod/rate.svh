    // SPDX-License-Identifier: Apache-2.0
    repeat (1230) @(negedge rx);
    if (!dut.core.synced) $fatal(1,"initial lock missing");
    feed("batch.hex");
    if ($test$plusargs("guarded")) begin
        if (dut.core.clock.acc[95:64]!==32'd3644697599) $fatal(1,"late batch");
        wait (dut.core.clock.acc[95:64]==32'd3644697600);
        $display("MIDNIGHT %0d",$time);
        repeat (150) @(negedge rx);
        if (!dut.core.synced || dut.core.stratum!==2) $fatal(1,"guard still active");
        feed("next.hex");
    end
    repeat (1200) @(negedge rx);
    $finish;
  end

  `define RATE dut.core.server
  reg seen_bucket=0;
  reg [11:0] bucket;
  always @(posedge net) if (!rst && `RATE.done) begin
      if (seen_bucket && bucket!==`RATE.bix) $fatal(1,"bucket changed");
      bucket <= `RATE.bix;
      seen_bucket <= 1;
      if (`RATE.rate_limit!==8 || `RATE.leak!==4096 || `RATE.kod_enable!==1)
          $fatal(1,"rate profile changed");
      if (`RATE.valid_w!==1 || !dut.core.synced || dut.core.time_rw[15:0]!==1)
          $fatal(1,"invalid request or generation");
      if (`RATE.leaked!==(!`RATE.allowed && `RATE.rng_x[39:24]<16'd4096))
          $fatal(1,"leak threshold mismatch");
      $display("RATE %0d %h %h %h %h %h %h",$time,dut.core.time_rw[95:32],
               `RATE.cnt,`RATE.cnt_n,`RATE.allowed,`RATE.leaked,dut.core.stratum);
  end
  `undef RATE
  initial #900000 $fatal(1,"RATE timeout");
endmodule
