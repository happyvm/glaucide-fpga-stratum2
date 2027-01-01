// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
module exact(input bit clk, net, sync, rx, tx, rst,
             input bit [3:0] rxd,
             input bit rx_dv,
             input bit [31:0] jump, input bit run_tx,
             output wire [26:0] age_div,
             output wire [22:0] res_div,
             output wire [18:0] progress,
             output wire [95:0] stamp,
             output wire [37:0] increment,
             output wire scanning, armed, violation,
             output wire [6:0] depth,
             output wire [15:0] remaining,
             output wire [3:0] txd,
             output wire tx_en, ns_end, ns_retry, opening, underrun, commit,
             output wire in_flight, launch, failed, ns_sfd, learn,
             output wire [1:0] attempts, ix,
             output wire [3:0] pending, mature, hits, held, left,
             output wire lookup_miss,
             output wire request, poll, confirmed, used, stale,
             output wire [7:0] age,
             output wire [31:0] timer);
  arty_top dut(
    .clk(clk), .clk_net(net), .clk_sync(sync), .clk_rx(rx), .clk_tx(tx),
    .rst_phy(rst), .rst(rst), .rst_net(rst), .rst_sync(rst), .rst_rx(rst), .rst_tx(rst),
    .rxd(rxd), .rx_dv(rx_dv), .rx_er(1'b0), .mdio_i(1'b1),
    .txd(txd), .tx_en(tx_en));
  assign commit = dut.core.tx_path.store.commit;
  assign ns_end = dut.core.icmp6.send_end && dut.core.icmp6.solicitation;
  assign ns_retry = dut.core.icmp6.retry;
  assign in_flight = dut.core.icmp6.in_flight;
  assign held = dut.core.client.nd_held;
  assign left = dut.core.client.res0;
  assign lookup_miss = dut.core.client.fail && dut.core.client.s_v6;
  assign launch = dut.core.icmp6.nd_launch;
  assign ns_sfd = dut.core.icmp6.sfd_edge;
  assign failed = dut.core.icmp6.failed;
  assign attempts = dut.core.icmp6.attempts;
  assign timer = dut.core.icmp6.timeout;
  assign opening = dut.core.icmp6.resolve_take;
  assign learn = dut.core.icmp6.learn_go;
  assign request = dut.core.client.send_v6;
  assign poll = dut.core.client.req6_valid;
  assign ix = dut.core.client.ix;
  assign pending = dut.core.client.awaiting_tx;
  assign mature = dut.core.client.tx_mature;
  assign confirmed = dut.core.client.confirmed;
  assign hits = dut.core.client.hits;
  assign used = dut.core.nbr.use0;
  assign age = dut.core.nbr.age0;
  assign stale = dut.core.nbr.stale0;
  assign underrun = dut.und;
  assign scanning = dut.core.client.st == 0 && !dut.core.client.sc_act
                    && dut.core.icmp6.st == 0;
  assign depth = dut.core.tx_path.store.depth;
  assign remaining = dut.core.lat.remaining;
  // Four static off-link addresses share one IPv6 next hop.
  assign violation = dut.core.client.nd_flight != in_flight
                   || dut.core.client.res1 != left || dut.core.client.res2 != left
                   || dut.core.client.res3 != left
                   || dut.core.client.lost || dut.core.client.changed
                   || |dut.core.client.nd_unreachable || dut.core.nbr.flush
                   || dut.core.tx_path.store.mute
                   || (learn && dut.core.icmp6.na_s)
                   || (request && (dut.core.client.nh6 != 128'hfe800000000000000000000000000001
                                 || dut.core.nbr.fresh0));
  assign armed = dut.core.icmp6.armed;
  assign age_div = dut.core.nbr.age_div;
  assign res_div = dut.core.client.res_div;
  assign progress = dut.core.lat.progress;
  assign stamp = dut.core.clock.acc;
  assign increment = dut.core.clock.inc[37:0];

  // Advance only the free-running counters relevant to this experiment.
  // The driver stops before their next carry and before every transaction.
  always @(negedge clk) if (jump != 0) begin
    dut.core.clock.acc <= stamp + ({58'b0, increment} * jump * 2);
    dut.core.nbr.age_div <= age_div + jump[26:0];
    dut.core.client.res_div <= res_div + jump[22:0];
    if (run_tx) dut.core.lat.progress <= progress + jump[19:1];
  end
endmodule
