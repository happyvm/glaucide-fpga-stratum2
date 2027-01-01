// SPDX-License-Identifier: Apache-2.0
  // Probe at the registered inputs. Bit order matches the grant word.
  wire [4:0] offers={dut.core.h0_rx_valid,dut.core.ic6r_rx_valid,
     dut.core.ie4r_rx_valid,dut.core.cq6_rx_valid,dut.core.cq4_rx_valid};
  wire [4:0] busy={dut.core.tx_arb.st,dut.core.arb6.st,dut.core.arb4.st,
                   dut.core.uarb6.st,dut.core.uarb4.st};
  wire [4:0] free_port={!dut.core.tx_arb.st && dut.core.eh_tx_ready,
     !dut.core.arb6.st && dut.core.a6r_tx_ready,!dut.core.arb4.st && dut.core.a4r_tx_ready,
     !dut.core.uarb6.st && dut.core.uq6_tx_ready,!dut.core.uarb4.st && dut.core.uq4_tx_ready};
  wire [4:0] winners={dut.core.eh_tx_valid,dut.core.a6r_tx_valid,dut.core.a4r_tx_valid,
    dut.core.uq6_tx_valid,dut.core.uq4_tx_valid};
  wire [4:0] usable=free_port & offers & {5{!reserve}};
  reg [4:0] retained=0,previous=0;
  reg old_mask=0;
  always @(posedge net) if (!rst) begin
    if (pending==0 && (dut.core.uarb4.st || dut.core.udp4_tx.st ||
        dut.core.q4_rx_valid || dut.core.y4_rx_valid || dut.core.uq4_rx_valid ||
        dut.core.uy4_rx_valid || dut.core.arb4.st || !dut.core.a4r_tx_ready))
      $fatal(1,"empty lane");
    if ((offers & retained)!=retained || offers[1]) $fatal(1,"offer");
    if (|(grants & ~usable) || |(usable & ~winners)) $fatal(1,"arbitration");
    if (offers!=retained || previous!=offers || old_mask!=reserve || |grants || |usable ||
        (|offers && !reserve && (take || want)) || done || take)
      $display("PORT %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d %0d",$time,offers,grants,
        free_port,winners,reserve,take,done,pending,dut.core.route.hold,dut.core.route.drain,full,busy);
    retained<=offers & ~grants;
    previous<=offers;
    old_mask<=reserve;
  end
  always @(posedge rx) if (!rst && dut.core.rx_path.data.full) $fatal(1,"RX full");
  always @(posedge tx) if (!rst) begin
    if (dut.mii_tx.start) $display("START %0d",$time);
    if (dut.mii_tx.ended) $display("MAC %0d %0d",$time,dut.mii_tx.len);
  end
  final if (|retained) $fatal(1,"remaining offer");
