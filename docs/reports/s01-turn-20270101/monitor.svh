// SPDX-License-Identifier: Apache-2.0
  reg [4:0] retained=0, earned=0, spent=0;
  reg old_mask=0;
  wire [4:0] eligible=offers & (reserve ? earned : 5'b11111);
  wire [4:0] winners={dut.core.eh_tx_valid,dut.core.a6r_tx_valid,dut.core.a4r_tx_valid,
    dut.core.uq6_tx_valid,dut.core.uq4_tx_valid};
  always @(posedge net) if (!rst) begin
    if ((offers & retained)!=retained || offers[1]) $fatal(1,"lost offer");
    if (|(grants & ~(free_port & eligible)) || |(free_port & eligible & ~winners))
      $fatal(1,"ineligible or lost grant");
    if (reserve && |(grants & spent)) $fatal(1,"second use");
    if (dut.core.route.hold && |grants) $fatal(1,"overlap with reply");
    if (pending==0 && (busy!=0 || free_port!=31)) $fatal(1,"port busy without debt");
    if (take && |earned) $fatal(1,"bypass");
`ifdef DEFERRED
    if (earned[4:2]!={dut.core.tx_arb.deferred,dut.core.arb6.deferred,dut.core.arb4.deferred})
      $fatal(1,"permit mismatch");
    earned <= (reserve ? earned : 5'b11100) & ~grants & offers;
`endif
    spent <= reserve ? (spent | grants) : grants;
    if (offers!=retained || old_mask!=reserve || |grants || |(free_port & eligible)
        || done || take)
      $display("PORT %0d %0d %0d %0d %0d %0d %0d %0d %0d",$time,offers,grants,
        free_port,reserve,take,done,earned,pending);
    retained<=offers & ~grants;
    old_mask<=reserve;
  end
  reg active_rx=0, clock_seen=0;
  always @(posedge rx) if (!rst) begin
    if (!active_rx && symbol[4]) $display("RX %0d",$time+600);
    active_rx<=symbol[4];
    if (dut.core.rx_path.data.full) $fatal(1,"RX full");
  end
  always @(posedge clk) if (!rst) begin
    if (!clock_seen) $display("TIME %0d %h",$time,dut.core.clock.acc);
    clock_seen<=1;
    if (dut.core.tx_path.store.bad_e) $fatal(1,"stamp");
    if (dut.core.tx_path.store.sfd_e) $display("CAP %0d %h",$time,dut.core.tx_path.store.capv);
    if (dut.core.tx_path.store.ok_e) $display("RET %0d %h",$time,dut.core.tx_path.store.cap);
  end
  time edge_tx,sfd_pin,last_end=0;
  integer nib=0;
  reg [7:0] frame [0:1525];
  always @(posedge tx) edge_tx=$time;
  always @(negedge tx) if (!rst) begin
    if (dut.tsfd != (tx_en && nib==14) || dut.mii_tx.o_sfd != (tx_en && nib==15)) $fatal(1,"SFD");
    if (tx_en) begin
      if (nib==0 && edge_tx<last_end+960) $fatal(1,"IFG");
      if (nib>=3052) $fatal(1,"oversize");
      if (nib==15) sfd_pin=edge_tx;
      if (nib%2) frame[nib/2][7:4]=txd;
      else frame[nib/2][3:0]=txd;
      nib=nib+1;
    end else if (nib!=0) begin
      if (nib%2 || nib<144) $fatal(1,"size");
      $write("WIRE %0d ",sfd_pin);
      for (integer b=0;b<nib/2;b=b+1) $write("%02x",frame[b]);
      $display("");
      last_end=edge_tx;
      nib=0;
    end
  end
  final if (|retained || nib!=0) $fatal(1,"unfinished");
endmodule
