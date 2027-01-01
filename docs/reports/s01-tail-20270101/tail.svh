// SPDX-License-Identifier: Apache-2.0
// Observe the accepted MII packets and both sides of the buffered RX path.
  integer packed_id=1, read_id=1, net_id=1, observed_net=0;
  always @(posedge rx) if (!rst) begin
    if (dut.core.rx_path.raw_valid && dut.core.rx_path.raw_data[1])
      $display("LASTRX %0d %0d %0d",$time,rx_start,dut.core.rx_path.raw_data[0]);
    if (dut.core.rx_path.data.push && dut.core.rx_path.data.inp_data[1]) begin
      $display("PUSH %0d %0d %0d %0d",$time,packed_id,dut.core.rx_path.data.wbin,dut.core.rx_path.data.inp_data[0]);
      packed_id<=packed_id+1;
    end
  end
  always @(posedge clk) if (!rst && dut.core.rx_path.data.send && dut.core.rx_path.data.out_data[1]) begin
    $display("POP %0d %0d",$time,read_id);
    read_id<=read_id+1;
  end
  always @(posedge net) if (!rst) begin
    observed_net<=observed_net+1;
    if (dut.core.fcf_tx_valid && dut.core.fcf_tx_data[1]) begin
      $display("RXFCS %0d %0d %0d",$time,net_id,dut.core.fcf_tx_data[0]);
      net_id<=net_id+1;
    end
    if (dut.core.tx_arb.take_h)
      $display("L2 %0d %0d",$time,{dut.core.tx_arb.t3,dut.core.tx_arb.t2,dut.core.tx_arb.t1,dut.core.tx_arb.t0});
    if (dut.core.unreachable6.verified)
      $display("VERIFIED %0d %0d",$time,dut.core.unreachable6.tx_len);
    if (dut.core.icmp4.req_valid)
      $display("ECHO %0d %0d",$time,dut.core.icmp4.req_data[15:0]);
    if (dut.core.icmp4.reply || dut.core.icmp4.req_valid)
      $display("SRC4 %0d %0d %0d %0d %0d",$time,dut.core.i4p_rx_valid,dut.core.ie4p_tx_ready,dut.core.ie4p_tx_valid,dut.core.i4p_rx_data[1]);
    if (dut.core.unreachable6.send)
      $display("SRC6 %0d %0d %0d",$time,dut.core.unreachable6.tx_index,dut.core.unreachable6.last);
    if (dut.core.i4p_tx_valid && dut.core.i4p_tx_data[1])
      $display("RX4 %0d",$time);
    if (dut.core.a4p_tx_valid && dut.core.a4p_tx_data[1])
      $display("IP4 %0d",$time);
    if (dut.core.a6p_tx_valid && dut.core.a6p_tx_data[1])
      $display("IP6 %0d",$time);
    if (dut.core.ep_tx_valid && dut.core.ep_tx_data[1])
      $display("PAY %0d",$time);
    if (observed_net==42100)
      $display("INITIAL %0d %0d %0d %0d %0d %0d %0d %0d",$time,dut.core.rx_path.data.rbin,dut.core.rx_path.data.wbin,dut.core.tx_path.store.rptr,dut.core.tx_path.store.cptr,dut.core.tx_path.store.cpt,dut.core.tx_path.store.free,dut.core.unreachable6.tx_left);
  end
  // Inspect the exact prefix charged by the local service proof.
  integer initial_words=0, after_last=0;
  always @(posedge tx) if (!rst && initial_words < 1024) begin
    if (initial_words==0 && (dut.mii_tx.state!=0 || dut.txf_rx_valid ||
          dut.core.tx_path.w_rx_valid || dut.core.tx_path.unpack.n!=0))
      $fatal(1,"initial MAC backlog");
    if (after_last!=0) after_last<=after_last-1;
    if (dut.core.tx_path.store.snd) begin
      if (dut.core.tx_path.w_tx_data[5:0] != {4'hf,initial_words%16==15,1'b0})
        $fatal(1,"initial word shape");
      if (initial_words%16==15) after_last<=20;
      else after_last<=0;
      initial_words<=initial_words+1;
    end else if (initial_words>0 && after_last==0 && dut.core.tx_path.w_tx_ready)
      $fatal(1,"unexplained gap during initial prefix");
  end
