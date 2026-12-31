// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module rx_observe;
    `define TB_RX arty_channels_tb
    `define D_RX arty_channels_tb.dut
    `define C_RX arty_channels_tb.dut.core
    `define S_RX arty_channels_tb.dut.core.server
    `define E_RX arty_channels_tb.dut.core.rx_path.egress
    integer pre=0, vote;
    // At boot the calendar already sees the last 1/64 s. The guard closes
    // before the network consumes the incoming metadata in this sweep.
`ifdef TX_GUARD
    localparam GUARD_AT_BOOT=1'b1;
`else
    localparam GUARD_AT_BOOT=1'b0;
`endif
    initial begin
        if (!$value$plusargs("li=%d",vote)) $fatal(1,"Missing LI");
        @(negedge `TB_RX.rst);
        repeat (1000) @(posedge `TB_RX.sync);
        if (`C_RX.epoch_snapshot[15:0]!==1 || `C_RX.slow_time[15:0]!==1 ||
            `C_RX.sync.engine.state.stored_epoch!==1 ||
            `C_RX.sync.engine.servo.need_correction!==0 ||
            `C_RX.sync.engine.servo.observed_epoch!==1 ||
            `C_RX.sync.engine.servo.st!==4 ||
            `C_RX.sync.engine.servo.update_time!=={32'd3644697598,32'd0} ||
            `C_RX.sync.engine.leap_apply.armed!==vote[1:0] ||
            `C_RX.synced!==1 || `C_RX.stratum!=={vote[1:0],GUARD_AT_BOOT,5'd2})
            $fatal(1,"Incomplete synthetic lock");
        $display("RX boot %0d",$time);
    end
    always @(`TB_RX.symbol) if (!`TB_RX.rst && `TB_RX.symbol==5'h1d && pre==15)
        $display("RX launch %0d",$time);
    always @(posedge `TB_RX.rx) if (!`TB_RX.rst) begin
        if (`TB_RX.symbol==5'h1d && pre==15)
            $display("RX sample %0d %0d %0d",$time,`C_RX.epoch_snapshot[15:0],`C_RX.fast_time);
        if (`TB_RX.symbol==5'h15) pre=pre+1; else pre=0;
        if (`C_RX.rx_path.ingress.sfd_ev)
            $display("RX ingress %0d",$time);
        if (`C_RX.rx_path.ev.push && !`C_RX.rx_path.ev.inp_data)
            $display("RX push %0d",$time);
    end
    always @(posedge `TB_RX.clk) if (!`TB_RX.rst) begin
        if (`C_RX.rx_path.ev.pop && !`C_RX.rx_path.ev.out_data)
            $display("RX pop %0d",$time);
        if (`E_RX.is_sfd)
            $display("RX capture %0d %0d %0d %0d",$time,`C_RX.epoch_snapshot[15:0],
                `C_RX.fast_time,`E_RX.stamp);
        if (`E_RX.give) $display("RX give %0d %0d",$time,`E_RX.stamps_data);
        if (`C_RX.step_en)
            $display("RX applied %0d %0d %0d",$time,`C_RX.fast_time,`C_RX.step);
        if (`C_RX.clock.p_inc!==38'h2af31dc461) $fatal(1,"unexpected trim");
    end
    always @(posedge `TB_RX.net) if (!`TB_RX.rst) begin
        if (`S_RX.take_m)
            $display("RX take %0d %0d %0d %0d %0d",$time,
                `S_RX.n_rxts, `S_RX.pick6 ? `S_RX.meta6_data[15:0] : `S_RX.meta4_data[15:0],
                `S_RX.epoch,`S_RX.wrong_epoch);
        if (`S_RX.send_o && `S_RX.at40)
            $display("RX t3 %0d %0d %0d",$time,`S_RX.epoch,`S_RX.t3);
        if (`S_RX.done) $display("RX decision %0d %0d %0d %0d",$time,`S_RX.stale,`C_RX.synced,`C_RX.stratum);
        if (`S_RX.clock_step) $display("RX network %0d %0d",$time,`S_RX.epoch);
    end
    always @(posedge `TB_RX.sync) if (!`TB_RX.rst) begin
        if (`C_RX.sync.en)
            $display("RX command %0d %0d %0d",$time,`C_RX.slow_time[95:64],`C_RX.sync.ste);
    end
    always @(posedge `C_RX.stepped) $display("RX stepped %0d",$time);
endmodule
