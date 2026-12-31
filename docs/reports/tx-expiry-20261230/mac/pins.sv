// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Check every source handshake before the edge and every registered pin
// value after it. The expected wire, FCS and gap are built by pins.py.
module pins;
  reg clk_tx=0, rst_tx, mute, valid, ready_ref, launch_ref, mark_ref, en_ref;
  reg [9:0] data;
  reg [3:0] txd_ref;
  wire ready, en, launch, mark, und;
  wire [3:0] txd;
  integer fd, n, edges=0;
  reg [20:0] vector;
  mac_dut dut(
    .clk_tx(clk_tx), .rst_tx(rst_tx), .rst(1'b0), .mute(mute),
    .frames_data(data), .frames_valid(valid), .frames_ready(ready),
    .txd(txd), .tx_en(en), .sfd(launch), .underrun(und), .f_mark(mark)
  );
  initial begin
    fd=$fopen("pins.hex","r");
    if (!fd) $fatal(1,"no stimulus");
    while (!$feof(fd)) begin
      n=$fscanf(fd,"%h\n",vector);
      if (n!=1) $fatal(1,"invalid vector");
      {rst_tx,mute,valid,data,ready_ref,launch_ref,mark_ref,en_ref,txd_ref}=vector;
      #10;
      if ({ready,launch}!=={ready_ref,launch_ref})
        $fatal(1,"handshake or launch differs at edge %0d",edges);
      #10 clk_tx=1;
      #10;
      if ({mark,en,txd,und}!=={mark_ref,en_ref,txd_ref,1'b0})
        $fatal(1,"bad output at edge %0d, expected %b %b %h, got %b %b %h, under %b",
               edges,mark_ref,en_ref,txd_ref,mark,en,txd,und);
      #10 clk_tx=0;
      edges=edges+1;
    end
    $display("PASS %0d",edges);
    $finish;
  end
endmodule
