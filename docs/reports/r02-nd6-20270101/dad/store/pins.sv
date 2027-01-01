// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Same TX path, registered byte channel and MII transmitter as the Arty top.
module output_path(input clk, tx, rst, input [37:0] frame, input valid,
                   output ready, nd_sfd, tx_en, output [3:0] txd);
  wire tsfd, und, mute, tx_valid, tx_ready, rx_valid, rx_ready;
  wire [9:0] tx_data, rx_data;
  arty_top_core_tx_path path(
    .clk(clk), .rst(rst), .clk_tx(tx), .rst_tx(rst), .frames_data(frame),
    .frames_valid(valid), .frames_ready(ready), .time_rw(96'd0),
    .out_data(tx_data), .out_valid(tx_valid), .out_ready(tx_ready),
    .sfd(tsfd), .underrun(und), .mute(mute), .nd_sfd(nd_sfd), .stamps_ready(1'b1));
  arty_top_txhdl_chan #(.W(10)) txf_chan(
    .clk(tx), .rst(rst), .tx_data(tx_data), .tx_valid(tx_valid), .tx_ready(tx_ready),
    .rx_data(rx_data), .rx_valid(rx_valid), .rx_ready(rx_ready));
  arty_top_mii_tx mii_tx(
    .clk_tx(tx), .rst_tx(rst), .rst(rst), .frames_data(rx_data),
    .frames_valid(rx_valid), .frames_ready(rx_ready), .mute(mute),
    .txd(txd), .tx_en(tx_en), .sfd(tsfd), .underrun(und));
endmodule

module pins;
  reg clk=0, tx=0, rst=1;
  reg [37:0] data[0:2047];
  integer words, phase, cursor=0;
  wire ready, nd_sfd, tx_en;
  wire [3:0] txd;
  output_path dut(clk,tx,rst,data[cursor],!rst && cursor<words,ready,nd_sfd,tx_en,txd);
  always #5 clk=!clk;
  initial begin
    if (!$value$plusargs("phase=%d",phase)) $fatal(1);
    #(phase); forever #20 tx=!tx;
  end
  initial begin
    if (!$value$plusargs("words=%d",words) || words<=0 || words>=2048) $fatal(1);
    $readmemh("words.hex",data,0,words-1);
    repeat (12) @(negedge tx);
    rst=0;
    repeat (20000) @(posedge tx);
    if (cursor!=words || dut.path.store.depth!=0) $fatal(1,"not drained");
    $display("DRAIN %0d",cursor);
    $finish;
  end
  reg seen=0;
  always @(posedge clk) if (!rst) begin
    if (ready && cursor<words) cursor<=cursor+1;
    #1;
    if (nd_sfd!==seen) begin
      $display("NS %0d %b",$time-1,nd_sfd);
      seen=nd_sfd;
    end
  end
  `include "pins.svh"
