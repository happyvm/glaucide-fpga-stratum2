// SPDX-License-Identifier: Apache-2.0
// Exercise the actual generated bridges with the new one-entry queues on
// both sides, including bursts much faster than the normal NTP event rate.
`timescale 1ns/1ps
module arty_event_cross_case #(parameter KIND=0, W=140, WP=5, RP=10)(output reg done=0);
  localparam COUNT=180;
  reg wclk=0, rclk=0, rst=1;
  always #WP wclk=!wclk;
  initial begin #1; forever #RP rclk=!rclk; end
  reg [W-1:0] tx_data=0;
  reg tx_valid=0, rx_ready=0;
  wire tx_ready, rx_valid;
  wire [W-1:0] source_data, target_data, rx_data;
  wire source_valid, source_ready, target_valid, target_ready;

  arty_top_txhdl_chan_event #(.W(W)) source(wclk,rst,tx_data,tx_valid,tx_ready,
      source_data,source_valid,source_ready);
  arty_top_txhdl_chan_event #(.W(W)) target(rclk,rst,target_data,target_valid,target_ready,
      rx_data,rx_valid,rx_ready);
  generate
    if (KIND == 0) begin
      arty_top_core_stamp_tx_cross event_cross(wclk,rst,rclk,rst,
          source_data,source_valid,source_ready,target_data,target_valid,target_ready);
    end else if (KIND == 1) begin
      arty_top_core_sync_samples event_cross(rst,wclk,rst,rclk,rst,
          source_data,source_valid,source_ready,target_data,target_valid,target_ready);
    end else if (KIND == 2) begin
      arty_top_core_sync_status_cross event_cross(rst,wclk,rst,rclk,rst,
          source_data,source_valid,source_ready,target_data,target_valid,target_ready);
    end else begin
      arty_top_core_sync_misses event_cross(rst,wclk,rst,rclk,rst,
          source_data,source_valid,source_ready,target_data,target_valid,target_ready);
    end
  endgenerate

  function automatic [W-1:0] pattern(input integer seq);
    integer bit_index;
    reg [31:0] random;
    begin
      random = 32'h9e3779b9 * (seq + 1);
      for (bit_index=0; bit_index<W; bit_index=bit_index+1)
        pattern[bit_index] = random[bit_index % 32] ^ ((bit_index / 32) & 1);
    end
  endfunction

  integer sent=0, received=0, rcycle=0;
  always @(posedge wclk) if (!rst && tx_valid && tx_ready) sent=sent+1;
  always @(negedge wclk) begin
    tx_valid = !rst && sent < COUNT;
    tx_data = pattern(sent);
  end
  always @(negedge rclk) begin
    rcycle=rcycle+1;
    rx_ready = !rst && rcycle % 79 >= 17 && rcycle % 7 != 3;
  end
  always @(posedge rclk) if (!rst && rx_ready && rx_valid) begin
    if (received >= sent || rx_data !== pattern(received))
      $fatal(1,"bridge %0d lost, repeated or corrupted event %0d",KIND,received);
    received=received+1;
  end

  initial begin
    #200;
    rst=0;
    wait(received == COUNT);
    repeat(80) @(negedge rclk);
    if (sent != COUNT || received != COUNT || rx_valid)
      $fatal(1,"bridge %0d event accounting mismatch",KIND);
    done=1;
  end
endmodule

module arty_event_cross_tb;
  wire d0,d1,d2,d3;
  arty_event_cross_case #(.KIND(0),.W(140),.WP(5),.RP(10)) tx(d0);
  arty_event_cross_case #(.KIND(1),.W(380),.WP(10),.RP(20)) samples(d1);
  arty_event_cross_case #(.KIND(2),.W(217),.WP(20),.RP(10)) status(d2);
  arty_event_cross_case #(.KIND(3),.W(18),.WP(10),.RP(20)) misses(d3);
  initial begin
    wait(d0 && d1 && d2 && d3);
    $display("PASS: four generated event bridges, 720 ordered transfers and backpressure");
    $finish;
  end
  initial begin
    #2000000;
    $fatal(1,"event bridge timeout");
  end
endmodule
