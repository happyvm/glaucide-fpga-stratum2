// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module guard_edges;
    `define NTPCORE arty_channels_tb.dut.core
    `define NTPSRV arty_channels_tb.dut.core.server
    reg held = 0;
    always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
        if (`NTPSRV.stratum[5] !== held)
            $display("GUARD %0d %b", $time, `NTPSRV.stratum[5]);
        held <= `NTPSRV.stratum[5];
        if (`NTPSRV.stratum[5] && (`NTPSRV.go || `NTPSRV.send_m ||
            (`NTPSRV.send_o && `NTPSRV.o_last && !`NTPSRV.abort)))
            $fatal(1,"guard bypass");
        if (`NTPSRV.send_o && `NTPSRV.o_last)
            $display("LAST %0d %b", $time, `NTPSRV.abort);
    end
    always @(posedge arty_channels_tb.sync) if (!arty_channels_tb.rst &&
        `NTPCORE.sync.engine.state.closing && !`NTPCORE.sync.engine.state.inhibit)
        $display("CLOSING %0d", $time);
endmodule
