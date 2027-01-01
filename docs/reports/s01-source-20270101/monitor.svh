// SPDX-License-Identifier: Apache-2.0
  wire rx4_empty=dut.core.icmp4.reply && !dut.core.i4p_rx_valid;
  wire rx6_empty=dut.core.icmp6.echo && !dut.core.i6p_rx_valid;
  reg [6:0] gaps4=0,gaps6=0;
  reg [5:0] ip_start=0,arb_start=0,udp_start=0;
  reg [1:0] eth_start=0;
  wire hdr_fire=dut.core.eh_tx_valid;
  wire live_eth=dut.core.eh_rx_valid || dut.core.eth_tx.prefix.st!=0 ||
    (dut.core.eth_tx.p_chan.head_v && dut.core.eth_tx.p_chan.head[1]) ||
    (dut.core.eth_tx.p_chan.tail_v && dut.core.eth_tx.p_chan.tail[1]) ||
    (dut.core.eth_tx.b_chan.head_v && dut.core.eth_tx.b_chan.head[1]) ||
    (dut.core.eth_tx.b_chan.tail_v && dut.core.eth_tx.b_chan.tail[1]);
  wire descriptor_work=dut.core.uq4_tx_valid || dut.core.uq6_tx_valid ||
    dut.core.uq4_rx_ready || dut.core.uq6_rx_ready || dut.core.uy4_tx_valid ||
    dut.core.uy6_tx_valid || dut.core.uy4_rx_ready || dut.core.uy6_rx_ready ||
    dut.core.udp4_tx.st>=4 || dut.core.udp6_tx.st>=4 ||
    dut.core.ut4r_tx_valid || dut.core.ut6r_tx_valid ||
    dut.core.a4r_tx_valid || dut.core.a6r_tx_valid ||
    dut.core.h1_tx_valid || dut.core.h2_tx_valid;
  integer local_work=0,header_work=0,client_work=0,rx_wait4=0,rx_wait6=0;
  integer eligible_gaps=0,eligible_rx=0,raw_absent=0;
  always @(posedge net) if (!rst) begin
    if (gaps4[0]!=rx4_empty) $display("MISS4 %0d %0d",$time,rx4_empty);
    if (gaps6[0]!=rx6_empty) $display("MISS6 %0d %0d",$time,rx6_empty);
    gaps4<={gaps4[5:0],rx4_empty};
    gaps6<={gaps6[5:0],rx6_empty};
    eth_start<={eth_start[0],hdr_fire};
    ip_start<={ip_start[4:0],dut.core.h1_tx_valid || dut.core.h2_tx_valid};
    arb_start<={arb_start[4:0],dut.core.a4r_tx_valid || dut.core.a6r_tx_valid};
    udp_start<={udp_start[4:0],dut.core.ut4r_tx_valid || dut.core.ut6r_tx_valid};
    if (dut.core.tx_arb.st && dut.core.tx_arb.gr==0 && !dut.core.p0_rx_valid)
      $fatal(1,"ARP payload");
    if (pending!=0 && !dut.core.route.st) begin
      if ((!dut.core.tx_arb.st && dut.core.tx_arb.hdr_ready && !dut.core.tx_arb.any) ||
          (dut.core.tx_arb.st && dut.core.tx_arb.payload_ready && !dut.core.tx_arb.pv))
        raw_absent=raw_absent+1;
      if (!pressure_net && !dut.core.ef_tx_valid && !dut.core.eth_tx.fcs.inp_valid) begin
        if (want) eligible_gaps=eligible_gaps+1;
        if (!live_eth) begin
          if (hdr_fire || descriptor_work) header_work=header_work+1;
          else if (dut.core.cy4_tx_valid && dut.core.cy4_tx_ready) client_work=client_work+1;
          else $fatal(1,"header");
        end else if (head_in[1] || |eth_start ||
                     (no_word[2] && (ip_start[3] || arb_start[4] || udp_start[5])))
          local_work=local_work+1;
        else if (no_word[2] && (gaps4[5] || gaps6[6])) begin
          if (want) eligible_rx=eligible_rx+1;
          if (gaps4[5]) rx_wait4=rx_wait4+1;
          else rx_wait6=rx_wait6+1;
        end else $fatal(1,"gap");
      end
    end
  end
  final $display("WHY %0d %0d %0d %0d %0d %0d %0d %0d",raw_absent,local_work,
     header_work,client_work,rx_wait4,rx_wait6,eligible_gaps,eligible_rx);
