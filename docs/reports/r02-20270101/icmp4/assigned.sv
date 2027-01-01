// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// N01 tests IPv6 parsing with both addresses already assigned. Use the
// existing no-DAD configuration only for this simulation. The unchanged
// France DAD sequence is exercised independently with dad/mii/run.py.
module assigned_fixture;
  initial force arty_channels_tb.dut.core.icmp6.dad_transmits = 8'd0;
endmodule
