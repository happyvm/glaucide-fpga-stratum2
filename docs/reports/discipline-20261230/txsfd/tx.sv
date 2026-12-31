// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module tx_track;
    `define TBXTX arty_channels_tb
    `define CRTX arty_channels_tb.dut.core
    `define STX arty_channels_tb.dut.core.server
    always @(posedge `CRTX.synced) $display("LOCK %0d", $time);
    always @(posedge `TBXTX.sync) if (!`TBXTX.rst) begin
        if (`CRTX.sync.engine.leap_apply.due)
            $display("ISSUE %0d %h", $time,`CRTX.sync.engine.leap_apply.step);
        if (`CRTX.sync.engine.servo.leaps_valid)
            $display("NOTICE %0d %h", $time,`CRTX.sync.engine.servo.leaps_data);
    end
    always @(posedge `TBXTX.clk) if (!`TBXTX.rst) begin
        if (`CRTX.clock.step_en)
            $display("APPLY %0d %h", $time,`CRTX.clock.step);
        if (`CRTX.tx_path.store.sfd_e)
            $display("CAPTURE %0d %h", $time,`CRTX.epoch_snapshot[15:0]);
    end
    always @(posedge `TBXTX.dut.tsfd)
        $display("SFD %0d %h %h",$time,`CRTX.clock.acc,`CRTX.epoch_snapshot[15:0]);
    always @(posedge `TBXTX.net) if (!`TBXTX.rst) begin
        if (`STX.done)
            $display("DEC %0d %h %h %h %h %h %h",$time,`STX.m_rxts,`STX.xl_barrier,`STX.xl_floor,`STX.xl_lookup,
                     `STX.age,{`STX.xl_barred,`STX.xl_have_floor,`STX.clock_ok,`STX.cache_ok,`STX.monotonic,`STX.fresh,`STX.matching,`STX.consume});
        if (`STX.record_stamp)
            $display("RECORD %0d %h %h", $time,`STX.tx_stamp, `STX.xl_barrier);
        if (`STX.send_o && `STX.at40)
            $display("T3 %0d %h %h %h", $time,`STX.t3,`CRTX.time_rw,`STX.stale);
    end
endmodule
