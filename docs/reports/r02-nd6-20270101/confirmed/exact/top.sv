// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module exact(input bit clk, net, sync, rx, tx, rst,
             output wire [3:0] txd,
             output wire tx_en, ns_end, ns_retry, opening, underrun, commit,
             output wire in_flight, launch, failed,
             output wire [1:0] attempts,
             output wire [31:0] timer);
  arty_top dut(
    .clk(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .rst_phy(rst), .rst(rst), .rst_net(rst), .rst_sync(rst), .rst_rx(rst), .rst_tx(rst),
    .rxd(4'd0), .rx_dv(1'b0), .rx_er(1'b0), .mdio_i(1'b1),
    .txd(txd), .tx_en(tx_en));
  assign commit = dut.core.tx_path.store.commit;
  assign ns_end = dut.core.icmp6.send_end && dut.core.icmp6.solicitation;
  assign ns_retry = dut.core.icmp6.retry;
  assign in_flight = dut.core.icmp6.in_flight;
  assign launch = dut.core.icmp6.nd_launch;
  assign failed = dut.core.icmp6.failed;
  assign attempts = dut.core.icmp6.attempts;
  assign timer = dut.core.icmp6.timeout;
  assign opening = dut.core.icmp6.resolve_take;
  assign underrun = dut.und;
endmodule
