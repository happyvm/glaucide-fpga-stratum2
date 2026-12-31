// SPDX-License-Identifier: Apache-2.0
`timescale 1ns/1ps
// Passive extra root. Transactions are sampled before register updates.
// Payload fields in the log are hexadecimal, times are decimal nanoseconds.
module x02_watch;
  `define TBX arty_channels_tb
  `define CX arty_channels_tb.dut.core
  `define FX arty_channels_tb.dut.core.tx_path.store
  `define SX arty_channels_tb.dut.core.server
  `define EX arty_channels_tb.dut.core.stamp_tx_cross

  // Keep the entire wire trace, including boot traffic and zero-cookie frames.
  // Read TX midway through a symbol, logging its actual launch edge.
  time edge_tx;
  reg last_tx = 0, last_rx = 0, active = 0;
  always @(posedge `TBX.rx) if (!`TBX.rst) begin
    if (`TBX.symbol[4] || last_rx)
      $display("X02 RX %0d %h", $time, `TBX.symbol);
    last_rx = `TBX.symbol[4];
  end
  always @(negedge `TBX.tx) if (!`TBX.rst) begin
    if (`TBX.tx_en || last_tx || `TBX.dut.tsfd)
      $display("X02 TX %0d %h", edge_tx, {`TBX.dut.tsfd,`TBX.tx_en,`TBX.txd});
    last_tx = `TBX.tx_en;
  end
  always @(posedge `TBX.tx) begin
    edge_tx = $time;
    if (!`TBX.rst) begin
      if (`TBX.dut.und !== 1'b0 || `FX.bad !== 1'b0)
        $fatal(1, "X02 truncated MII output");
      if (`FX.start) $display("X02 START %0d", $time);
      if (`FX.snd && `FX.hlast) $display("X02 LAST %0d", $time);
      if (`FX.take_sfd) $display("X02 TAKE %0d", $time);
      if (`FX.ok) $display("X02 OK %0d %h", $time, `FX.win);
    end
  end

  reg [139:0] held;
  always @(posedge `TBX.clk) begin
    if (`TBX.rst && active) $fatal(1,"X02 expects one service interval");
    if (!`TBX.rst) begin
      if (!active) $display("X02 BOOT %0d", $time);
      active = 1;
      if (`FX.frames_valid && `FX.frames_ready)
        $display("X02 WORD %0d %h %h", $time, `FX.frames_data, {`FX.commit,`FX.rewind});
      if (`FX.commit)
        $display("X02 COMMIT %0d %h %h", $time, `FX.cookie_wr, `FX.cookie_data);
      if (`FX.sfd_e)
        $display("X02 CAP %0d %h %h %h", $time, `CX.clock.acc[95:32],
                 `FX.time_rw[95:32], `FX.capv);
      if (`FX.bad_e !== 1'b0) $fatal(1,"X02 bad resolution");
      if (`FX.ok_e)
        $display("X02 RETIRE %0d %h %h %h", $time, `FX.cookie_rd, `FX.cookie_head, `FX.cap);
      if (`FX.send !== (`FX.stamps_valid && `FX.stamps_ready))
        $fatal(1, "X02 completion handshake");
      if (`FX.send) $display("X02 SEND %0d %h", $time, `FX.stamps_data);
      if (`EX.launch) begin
        held = `EX.inp_data;
        $display("X02 LAUNCH %0d %h", $time, held);
      end
      if (`EX.pending && (!`EX.inp_valid || `EX.inp_data !== held))
        $fatal(1, "X02 event changed before acknowledgement");
      if (`EX.complete) $display("X02 ACK %0d %h", $time, `EX.inp_data);
    end
  end

  always @(posedge `TBX.net) if (!`TBX.rst) begin
    if (`EX.accept) $display("X02 ACCEPT %0d %h", $time, `EX.out_data);
    if ((`CX.net_st_rx_valid && `CX.net_st_rx_ready) ||
        `SX.stamp_tag[11] || `CX.client_present || `SX.record_stamp)
      $display("X02 NET %0d %h %h %h %h", $time, `CX.net_st_rx_data, `SX.tx_stamp,
               `SX.stamp_tag, {`CX.net_st_rx_valid,`CX.net_st_rx_ready,`CX.client_present,
                               `SX.record_stamp,`SX.xl_initializing});
    if (`SX.clock_step) $display("X02 EPOCH %0d", $time);
    if (`SX.done) begin
      $display("X02 DEC %0d %h %h %h %h %h %h %h %h %h %h %h",
               $time, `SX.sel6, `SX.m_src, `SX.m_dst, `SX.m_sport,
               `SX.m_rxts, `SX.xl_lookup, `SX.xl_client_rx, `SX.org,
               `SX.signed_w ? `SX.wire_id : 32'd0, `SX.xl_lookup_slot,
               {`SX.go_n,`SX.go_k,`SX.consume,`SX.main_hit,`SX.old_hit,`SX.stale});
      $display("X02 ROW %0d %h %h %h %h %h %h", $time, `SX.xl_ctx_q,
               `SX.xl_peer_q,`SX.xl_stamps_q,`SX.xl_old_ctx_q,`SX.xl_old_peer_q,`SX.xl_old_tx_q);
    end
    if (`SX.cancel_m) $display("X02 CANCEL %0d", $time);
    if (`SX.send_o && `SX.at40)
      $display("X02 T3 %0d %h %h %h", $time, `SX.t3, `SX.xl_t3, {`SX.xl_used,`SX.xl_from_old});
    if (`CX.rp_tx_valid && `CX.rp_tx_ready)
      $display("X02 OUT %0d %h", $time, `CX.rp_tx_data);
    if (`SX.send_o && `SX.o_last)
      $display("X02 END %0d %h %h %h %h %h", $time, `SX.xl_lookup_slot,
               {`SX.abort,`SX.save_ctx,`SX.promote},`SX.xl_ctx_q,`SX.xl_peer_q,`SX.xl_stamps_q);
  end
  final $display("X02 FINAL %0d %h %h %h", $time, `FX.cookie_wr, `FX.cookie_rd,
                 {`FX.pend,`FX.unres,`EX.pending,`CX.net_st_rx_valid,`TBX.tx_en});
endmodule
