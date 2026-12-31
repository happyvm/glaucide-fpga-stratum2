// SPDX-License-Identifier: Apache-2.0
// Passive observations of request channels in the split-clock simulation.
`timescale 1ns/1ps
module grant_watch;
  `define DUT_CORE arty_channels_tb.dut.core
  wire [1:0] v4 = {`DUT_CORE.ut4r_rx_valid, `DUT_CORE.ie4r_rx_valid};
  wire [1:0] r4 = {`DUT_CORE.ut4r_rx_ready, `DUT_CORE.ie4r_rx_ready};
  wire [1:0] v6 = {`DUT_CORE.ut6r_rx_valid, `DUT_CORE.ic6r_rx_valid};
  wire [1:0] r6 = {`DUT_CORE.ut6r_rx_ready, `DUT_CORE.ic6r_rx_ready};
  wire [3:0] ve = {`DUT_CORE.h3_rx_valid, `DUT_CORE.h2_rx_valid,
                   `DUT_CORE.h1_rx_valid, `DUT_CORE.h0_rx_valid};
  wire [3:0] re = {`DUT_CORE.h3_rx_ready, `DUT_CORE.h2_rx_ready,
                   `DUT_CORE.h1_rx_ready, `DUT_CORE.h0_rx_ready};
  integer both4 = 0, both6 = 0, both_eth = 0;
  integer wait4 = 0, wait6 = 0, wait_eth = 0;
  integer udp4 = 0, udp6 = 0, arp = 0, ip4 = 0, ip6 = 0, other = 0;
  always @(posedge arty_channels_tb.net) if (!arty_channels_tb.rst) begin
    if ((^{v4,v6,ve,v4&r4,v6&r6,ve&re}) === 1'bx) $fatal(1, "unknown request");
    if (|(v4 & r4) && &v4) both4 = both4 + 1;
    if (|(v6 & r6) && &v6) both6 = both6 + 1;
    if (|(ve & re) && |(ve & (ve - 4'd1))) both_eth = both_eth + 1;
    if (v4[1] && !r4[1]) wait4 = wait4 + 1;
    if (v6[1] && !r6[1]) wait6 = wait6 + 1;
    if (|(ve[2:1] & ~re[2:1])) wait_eth = wait_eth + 1;
    if (v4[1] && r4[1]) udp4 = udp4 + 1;
    if (v6[1] && r6[1]) udp6 = udp6 + 1;
    if (ve[0] && re[0]) arp = arp + 1;
    if (ve[1] && re[1]) ip4 = ip4 + 1;
    if (ve[2] && re[2]) ip6 = ip6 + 1;
    if (ve[3] && re[3]) other = other + 1;
  end
  final $display("GRANTS %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",
                 both4, both6, both_eth, wait4, wait6, wait_eth,
                 udp4, udp6, arp, ip4, ip6, other);
  `undef DUT_CORE
endmodule
