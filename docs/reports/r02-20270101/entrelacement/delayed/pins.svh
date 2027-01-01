// SPDX-License-Identifier: Apache-2.0
// Observe the internal launch slot separately from the registered MII pins.
// The transmitter consumes a slot even when it suppresses an expired reply.
  time edge_tx, sfd_pin, last_end=0;
  integer nib=0;
  reg [7:0] frame [0:1525];
  reg launch=0;
  always @(posedge tx) edge_tx=$time;
  always @(negedge tx) if (!rst) begin
    if (dut.und || dut.mii_tx.o_sfd !== launch) $fatal(1,"TX pipeline");
    launch=dut.tsfd;
    if (dut.mii_tx.muted) begin
      if (tx_en || txd!=0) $fatal(1,"active pins while muted");
    end else begin
      if (dut.tsfd != (tx_en && nib==14) || dut.mii_tx.o_sfd != (tx_en && nib==15))
        $fatal(1,"SFD position");
    end
    if (dut.mii_tx.o_sfd) $display("SLOT %0d %b",edge_tx,dut.mii_tx.muted);
    if (tx_en) begin
      if (nib==0 && edge_tx<last_end+960) $fatal(1,"IFG");
      if (nib>=3052) $fatal(1,"oversize");
      if (nib<15 && txd!=5) $fatal(1,"preamble");
      if (nib==15) begin
        if (txd!=13) $fatal(1,"SFD nibble");
        sfd_pin=edge_tx;
      end
      if (nib%2) frame[nib/2][7:4]=txd;
      else frame[nib/2][3:0]=txd;
      nib=nib+1;
    end else if (nib!=0) begin
      if (nib%2 || nib<144) $fatal(1,"incomplete pin frame");
      $write("WIRE %0d ",sfd_pin);
      for (integer b=0;b<nib/2;b=b+1) $write("%02x",frame[b]);
      $display("");
      last_end=edge_tx;
      nib=0;
    end
  end
  final if (nib!=0 || launch) $fatal(1,"unfinished");
endmodule
