// SPDX-License-Identifier: Apache-2.0
  integer highest=0, sn=0, size_net=0, size_mac=0, missing4=0, missing6=0;
  integer held4=0, held6=0;
  function automatic integer bytes_in(input [3:0] keep);
    case (keep)
      8: bytes_in=1;
      12: bytes_in=2;
      14: bytes_in=3;
      15: bytes_in=4;
      default: $fatal(1,"keep");
    endcase
  endfunction
  always @(posedge rx) if (!rst) begin
    if (dut.core.rx_path.data.full) $fatal(1,"RX FIFO capacity");
    if (dut.core.rx_path.raw_valid && dut.core.rx_path.raw_data[1])
      $display("WIRE %0d %0d %0d",$time,rx_start,dut.core.rx_path.raw_data[0]);
    if (dut.core.rx_path.data.push && dut.core.rx_path.data.inp_data[1])
      $display("BUFFER %0d %0d",$time,dut.core.rx_path.data.inp_data[0]);
  end
  always @(posedge clk) if (!rst) begin
    if (dut.core.tx_path.store.used>highest) begin
      highest=dut.core.tx_path.store.used;
      $display("PEAK %0d %0d",$time,highest);
    end
    if (dut.core.tx_path.store.rb!=dut.core.tx_path.store.rs_n)
      $display("BACK %0d %0d",$time,dut.core.tx_path.store.rs_n);
    if (dut.core.tx_path.store.full && !sn) $display("FULL %0d %0d %0d",$time,
        dut.core.tx_path.store.wptr-dut.core.tx_path.store.cptr,dut.core.tx_path.store.depth);
    sn=dut.core.tx_path.store.full;
  end
  always @(posedge net) if (!rst) begin
    if (dut.core.ef_tx_ready && dut.core.ef_tx_valid) begin
      size_net=size_net+bytes_in(dut.core.ef_tx_data[5:2]);
      if (done) begin
        $display("FRAME %0d %0d %0d",$time,size_net,dut.core.ef_tx_data[0]);
        size_net=0;
      end
    end
    if (dut.core.icmp4.req_valid) $display("BEGIN4 %0d",$time);
    if (dut.core.icmp6.echo_first && dut.core.icmp6.take) $display("BEGIN6 %0d",$time);
    if (dut.core.icmp4.reply) begin
      if (!dut.core.i4p_rx_valid) missing4=missing4+1;
      else if (!dut.core.ie4p_tx_ready) held4=held4+1;
      if (dut.core.ie4p_tx_valid && dut.core.ie4p_tx_data[1]) begin
        $display("END4 %0d %0d %0d",$time,missing4,held4);
        missing4=0;
        held4=0;
      end
    end
    if (dut.core.icmp6.echo) begin
      if (!dut.core.i6p_rx_valid) missing6=missing6+1;
      else if (!dut.core.ie6p_tx_ready) held6=held6+1;
      if (dut.core.ie6p_tx_valid && dut.core.ie6p_tx_data[1]) begin
        $display("END6 %0d %0d %0d",$time,missing6,held6);
        missing6=0;
        held6=0;
      end
    end
    if (dut.core.control4 || dut.core.control6)
      $display("CTRL %0d %0d %0d",$time,dut.core.control4,dut.core.control6);
  end
  always @(posedge tx) if (!rst) begin
    if (dut.core.tx_path.store.snd) begin
      $display("WORD %0d %0d",$time,dut.core.tx_path.w_tx_data[5:0]);
    end
    if (dut.mii_tx.start) $display("START %0d",$time);
    if (dut.mii_tx.ended) $display("MAC %0d %0d",$time,dut.mii_tx.len);
  end
