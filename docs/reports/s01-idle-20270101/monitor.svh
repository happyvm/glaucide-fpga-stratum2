// SPDX-License-Identifier: Apache-2.0
  reg old_pressure=0, old_block=0;
  wire block_sys=dut.core.tx_path.store.frames_valid && !dut.core.tx_path.store.frames_ready;
  wire pressure_net=!dut.core.ef_tx_ready;
  wire [10:0] committed=dut.core.tx_path.store.cptr-dut.core.tx_path.store.rptr;
  always @(posedge clk) if (!rst) begin
    if (block_sys!=old_block) $display("BLOCK %0d %0d",$time,block_sys);
    if (block_sys && committed<644) $fatal(1,"committed prefix");
    old_block<=block_sys;
  end
  reg [2:0] no_head=7, no_word=0;
  reg [1:0] head_in=0;
  always @(posedge net) if (!rst) begin
    no_head<={no_head[1:0],!dut.core.tx_arb.st && dut.core.tx_arb.hdr_ready && !dut.core.tx_arb.any};
    no_word<={no_word[1:0],dut.core.tx_arb.st && dut.core.tx_arb.payload_ready && !dut.core.tx_arb.pv};
    head_in<={head_in[0],dut.core.eth_tx.prefix.take_h};
    if (dut.core.eth_tx.bound.drain) $fatal(1,"length");
    if (!pressure_net && !dut.core.ef_tx_valid && !dut.core.eth_tx.fcs.inp_valid &&
        !(no_head[2] || no_word[2] || head_in[1])) $fatal(1,"unexplained gap");
    if (pressure_net!=old_pressure) $display("STALL %0d %0d",$time,pressure_net);
    old_pressure<=pressure_net;
    if (want && !take)
      $display("CAUSE %0d %0d %0d %0d %0d %0d %0d %0d %0d",$time,pending,pressure_net,
        dut.core.ef_tx_valid,dut.core.eth_tx.fcs.inp_valid,committed,no_head[2],no_word[2],head_in[1]);
  end
