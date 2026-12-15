// SPDX-License-Identifier: Apache-2.0
//
// Board top of the NTP server on the Digilent Arty A7-100T (task T1.11):
// clocks, reset sequencing and the PHY pins around the generated module
// `arty_top` (rtl/src/top.rs, written to out/top/arty_top.v by
// `cargo run -p ntp_fpga --bin top_gen`). Hand-written: only Xilinx
// 7-series primitives (MMCME2_BASE, BUFG, ODDR, IOBUF, PULLUP).
// Port names are those of constraints/arty_a7_100.xdc.
//
// Clocks
//   clk_100 (E3, 100 MHz) -> MMCME2_BASE u_mmcm, VCO 1000 MHz:
//     CLKOUT0 /10 = 100 MHz -> BUFG -> clk_sys  (`clk` of arty_top)
//     CLKOUT1 /40 =  25 MHz -> BUFG -> clk_25   (discipline and PHY reference)
//     CLKOUT2 /20 =  50 MHz -> BUFG -> clk_net  (network protocol engines)
//   These three clocks have phase zero and remain related for timing.
//   eth_ref_clk = clk_25 forwarded through an ODDR (D1 = 1, D2 = 0), so the
//   pin is driven by an IOB register and not by a clock net through fabric.
//   eth_rx_clk (F15) and eth_tx_clk (H16) each drive an ungated BUFG.
//
// The system sequencer holds reset while the MMCM locks. On each PHY
// clock, a two-flop reset synchroniser asserts even with no clock and
// releases on two local edges. The PHY may start those clocks after
// clk_sys has left reset. MII logic takes only its local reset.
//
// PHY management
//   eth_rstn <= phy_rstn, eth_mdc <= mdc (registers of phy_init),
//   eth_mdio through an IOBUF: driven by mdio_o while mdio_oe, read back as
//   mdio_i. A weak PULLUP on the pad keeps the line high when released
//   (the board also has a pull-up resistor).
//
// MII data
//   eth_rxd / eth_rx_dv / eth_rx_er go to input capture flops in mii_rx
//   (clk_rx). The decoder reads those flops, and its SFD event retains the
//   timing of the unpipelined input. The XDC packs those flops into the IOB.
//   eth_txd / eth_tx_en come straight from mii_tx's registers (clk_tx), so
//   Vivado can pack them in the IOB (IOB TRUE in the XDC). eth_col and
//   eth_crs are declared (the XDC places them) and unused.
`timescale 1ns / 1ps
module arty_top_board (
  input  wire       clk_100,
  // DP83848J, MII
  output wire       eth_ref_clk,
  output wire       eth_rstn,
  output wire       eth_mdc,
  inout  wire       eth_mdio,
  input  wire       eth_rx_clk,
  input  wire       eth_rx_dv,
  input  wire       eth_rx_er,
  input  wire [3:0] eth_rxd,
  input  wire       eth_tx_clk,
  output wire       eth_tx_en,
  output wire [3:0] eth_txd,
  input  wire       eth_col,
  input  wire       eth_crs
);
  // ------------------------------------------------------------------
  // clk_100 -> MMCM -> clk_sys (100 MHz), clk_25 (25 MHz)
  // ------------------------------------------------------------------
  wire clk_100_ibuf, mmcm_fb, mmcm_fb_buf, clkout0_sys, clkout1_25, clkout2_net;
  wire clk_sys, clk_25, clk_net, locked;

  IBUF u_clk_100_ibuf (.I(clk_100), .O(clk_100_ibuf));

  MMCME2_BASE #(
    .BANDWIDTH("OPTIMIZED"),
    .CLKIN1_PERIOD(10.000),
    .DIVCLK_DIVIDE(1),
    .CLKFBOUT_MULT_F(10.000),   // VCO 1000 MHz (600..1200 MHz, speed -1)
    .CLKFBOUT_PHASE(0.000),
    .CLKOUT0_DIVIDE_F(10.000),  // 100 MHz
    .CLKOUT0_PHASE(0.000),
    .CLKOUT0_DUTY_CYCLE(0.500),
    .CLKOUT1_DIVIDE(40),        // 25 MHz
    .CLKOUT1_PHASE(0.000),
    .CLKOUT1_DUTY_CYCLE(0.500),
    .CLKOUT2_DIVIDE(20),        // network50MHz, same MMCM phase as time100
    .CLKOUT2_PHASE(0.000),
    .CLKOUT2_DUTY_CYCLE(0.500),
    .REF_JITTER1(0.010),
    .STARTUP_WAIT("FALSE")
  ) u_mmcm (
    .CLKIN1(clk_100_ibuf),
    .CLKFBIN(mmcm_fb_buf),
    .CLKFBOUT(mmcm_fb),
    .CLKFBOUTB(),
    .CLKOUT0(clkout0_sys),
    .CLKOUT0B(),
    .CLKOUT1(clkout1_25),
    .CLKOUT1B(),
    .CLKOUT2(clkout2_net),
    .CLKOUT2B(),
    .CLKOUT3(),
    .CLKOUT3B(),
    .CLKOUT4(),
    .CLKOUT5(),
    .CLKOUT6(),
    .LOCKED(locked),
    .PWRDWN(1'b0),
    .RST(1'b0)
  );

  BUFG u_fb_bufg  (.I(mmcm_fb),     .O(mmcm_fb_buf));
  BUFG u_sys_bufg (.I(clkout0_sys), .O(clk_sys));
  BUFG u_25_bufg  (.I(clkout1_25),  .O(clk_25));

  BUFG u_net_bufg (.I(clkout2_net), .O(clk_net));

  // eth_ref_clk: 25 MHz forwarded by an output DDR register.
  wire eth_ref_clk_q;
  ODDR #(
    .DDR_CLK_EDGE("SAME_EDGE"),
    .INIT(1'b0),
    .SRTYPE("SYNC")
  ) u_ref_oddr (
    .Q(eth_ref_clk_q), .C(clk_25), .CE(1'b1),
    .D1(1'b1), .D2(1'b0), .R(1'b0), .S(1'b0)
  );
  OBUF u_ref_obuf (.I(eth_ref_clk_q), .O(eth_ref_clk));

  // ------------------------------------------------------------------
  // Reset sequencer (clk_sys)
  // ------------------------------------------------------------------
  (* ASYNC_REG = "TRUE" *) reg [1:0] locked_s = 2'b00;
  always @(posedge clk_sys or negedge locked) begin
    if (!locked) locked_s <= 2'b00;
    else         locked_s <= {locked_s[0], 1'b1};
  end

  localparam [7:0] SEQ_RELEASE = 8'd160;
  reg [7:0] seq = 8'd0;
  reg       rst = 1'b1;
  always @(posedge clk_sys) begin
    if (!locked_s[1]) begin
      seq <= 8'd0;
      rst <= 1'b1;
    end else begin
      if (seq != SEQ_RELEASE) seq <= seq + 8'd1;
      rst <= (seq < SEQ_RELEASE);
    end
  end

  // ------------------------------------------------------------------
  // MII clocks and local resets
  // ------------------------------------------------------------------
  wire rx_clk_ibuf, clk_rx, tx_clk_ibuf, clk_tx;
  IBUF u_rx_clk_ibuf (.I(eth_rx_clk), .O(rx_clk_ibuf));
  IBUF u_tx_clk_ibuf (.I(eth_tx_clk), .O(tx_clk_ibuf));
  BUFG u_rx_bufg (.I(rx_clk_ibuf), .O(clk_rx));
  BUFG u_tx_bufg (.I(tx_clk_ibuf), .O(clk_tx));

  (* ASYNC_REG = "TRUE" *) reg [1:0] rx_reset_s = 2'b11;
  (* ASYNC_REG = "TRUE" *) reg [1:0] tx_reset_s = 2'b11;
  always @(posedge clk_rx or posedge rst) begin
    if (rst) rx_reset_s <= 2'b11;
    else     rx_reset_s <= {rx_reset_s[0], 1'b0};
  end
  always @(posedge clk_tx or posedge rst) begin
    if (rst) tx_reset_s <= 2'b11;
    else     tx_reset_s <= {tx_reset_s[0], 1'b0};
  end

  // ------------------------------------------------------------------
  // MDIO
  // ------------------------------------------------------------------
  wire mdio_o, mdio_oe, mdio_i;
  IOBUF u_mdio_iobuf (.IO(eth_mdio), .I(mdio_o), .T(~mdio_oe), .O(mdio_i));
  PULLUP u_mdio_pullup (.O(eth_mdio));
  // The MDIO state machine samples near the end of the MDC low half.
  // Two clk_sys stages fit inside that interval.
  (* ASYNC_REG = "TRUE" *) reg [1:0] mdio_s = 2'b11;
  always @(posedge clk_sys) mdio_s <= {mdio_s[0], mdio_i};

  // ------------------------------------------------------------------
  // The design
  // ------------------------------------------------------------------
  wire phy_rstn, mdc, link_up, id_ok, phy_ready;
  arty_top u_top (
    .clk_rx(clk_rx),
    .clk_tx(clk_tx),
    .clk(clk_sys),
    .clk_net(clk_net),
    .clk_sync(clk_25),
    .rst(rst),
    .rst_rx(rx_reset_s[1]),
    .rst_tx(tx_reset_s[1]),
    .rxd(eth_rxd),
    .rx_dv(eth_rx_dv),
    .rx_er(eth_rx_er),
    .mdio_i(mdio_s[1]),
    .txd(eth_txd),
    .tx_en(eth_tx_en),
    .phy_rstn(phy_rstn),
    .mdc(mdc),
    .mdio_o(mdio_o),
    .mdio_oe(mdio_oe),
    .link_up(link_up),
    .id_ok(id_ok),
    .phy_ready(phy_ready)
  );
  assign eth_rstn = phy_rstn;
  assign eth_mdc  = mdc;

  // eth_col, eth_crs: carrier sense and collision are not used (full
  // duplex, auto-negotiated); the ports exist for the XDC.
endmodule
