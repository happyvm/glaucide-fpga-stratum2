// SPDX-License-Identifier: Apache-2.0
// Cold off-link resolution. All MII pins are local simulation signals.
`timescale 1ns/1ps
module resolve_mii;
  reg clk=0,net=0,sync=0,rx=0,tx=0,rst=1;
  wire tx_en;
  wire [3:0] txd;
  always #5 clk=!clk;
  initial begin #5; forever #10 net=!net; end
  initial begin #15; forever #20 sync=!sync; end
  initial begin #2; forever #20 rx=!rx; end
  initial begin #7; forever #20 tx=!tx; end
  reg [4:0] symbol=0;
  arty_top dut(.rst_phy(rst),.clk(clk),.clk_net(net),.clk_sync(sync),.clk_rx(rx),.clk_tx(tx),
    .rst(rst),.rst_net(rst),.rst_sync(rst),.rst_rx(rst),.rst_tx(rst),
    .rxd(symbol[3:0]),.rx_dv(symbol[4]),.rx_er(1'b0),.mdio_i(1'b1),
    .txd(txd),.tx_en(tx_en));

  reg v6,learn;
  integer n,win,k,tries=0,count=0;
  integer nib=0;
  reg [7:0] bytes[0:127];
  integer b;
  reg [31:0] crc;
  always @(negedge tx) if(!rst) begin
    if(tx_en) begin
      if(nib>=256) $fatal(1,"long frame");
      if(nib[0]) bytes[nib/2][7:4]=txd;
      else bytes[nib/2][3:0]=txd;
      if(nib==15) begin
        if(bytes[7]!==8'hd5) $fatal(1,"SFD");
        $display("SFD family=IPv%0d window=%0d accelerated_ns=%0d",v6?6:4,win,$time);
      end
      nib=nib+1;
    end else if(nib>0) begin
      crc=32'hffffffff;
      for(k=8;k<nib/2;k=k+1) begin
        crc=crc^bytes[k];
        for(b=0;b<8;b=b+1)
          crc=(crc>>1)^(crc[0]?32'hedb88320:32'd0);
      end
      if(crc!==32'hdebb20e3) $fatal(1,"bad FCS");
      if(learn && count==1) begin
        if(nib!=244 || {bytes[20],bytes[21],bytes[28]}!==24'h86dd11 ||
           {bytes[64],bytes[65]}!==16'd123 || bytes[70][2:0]!==3'd3)
          $fatal(1,"UDP/IPv6 poll");
        if({bytes[8],bytes[9],bytes[10],bytes[11],bytes[12],bytes[13]}!==48'h020000000042)
          $fatal(1,"wrong next hop MAC");
        for(k=0;k<16;k=k+1)
          if(bytes[46+k]!==dut.core.up0_addr[127-8*k-:8]) $fatal(1,"wrong peer");
      end else if(v6) begin
        if(nib!=196 || {bytes[20],bytes[21],bytes[28],bytes[62]}!==32'h86dd3a87)
          $fatal(1,"NS length/type %d",nib);
        for(k=0;k<16;k=k+1)
          if(bytes[70+k]!==dut.core.gateway6[127-8*k-:8]) $fatal(1,"NS neighbour");
      end else if(nib!=144 || {bytes[20],bytes[21],bytes[28],bytes[29]}!==32'h08060001 ||
          {bytes[46],bytes[47],bytes[48],bytes[49]}!==dut.core.gateway)
        $fatal(1,"ARP length/type/target %d",nib);
      count=count+1;
      nib=0;
    end
  end
  always @(posedge net) if(!rst && dut.core.client.fail) tries=tries+1;

  reg [95:0] synthetic_time=0;
  integer notices=0,polls=0;
  always @(posedge net) if(!rst && learn) begin
    if(dut.core.icmp6.ck1 && dut.core.icmp6.is_na) begin
      if(dut.core.icmp6.na_s!==(notices==0)) $fatal(1,"wrong S bit");
      notices=notices+1;
    end
    if(dut.core.client.req6_valid) begin
      if(dut.core.client.now_t!==2) $fatal(1,"unexpected poll tick");
      polls=polls+1;
    end
  end
  task set_tick(input [31:0] ntp_tick);
    begin
      synthetic_time={6'd0,ntp_tick,58'd0};
      repeat(48) @(negedge net);
    end
  endtask
  // Two complete announcements from fe80::1 to ff02::1, including
  // the checksum, TLLA option, preamble and little-endian Ethernet FCS.
  task send_na(input reg solicited);
    reg [783:0] packet;
    integer j;
    begin
      packet={
        64'h55555555555555d5,48'h333300000001,48'h020000000042,16'h86dd,
        64'h6000000000203aff,128'hfe800000000000000000000000000001,
        128'hff020000000000000000000000000001,
        solicited ? 64'h88009759e0000000 : 64'h8800d759a0000000,
        128'hfe800000000000000000000000000001,64'h0201020000000042,
        solicited ? 32'hf1da9f92 : 32'hf86b21e7
      };
      for(j=0;j<98;j=j+1) begin
        @(negedge rx); symbol={1'b1,packet[779-8*j-:4]};
        @(negedge rx); symbol={1'b1,packet[783-8*j-:4]};
      end
      @(negedge rx); symbol=0;
      repeat(600) @(negedge net);
    end
  endtask
  initial begin
    force dut.core.client.time_rw=synthetic_time;
    learn=$test$plusargs("na");
    v6=$test$plusargs("v6") || learn;
    if(v6) begin
      force dut.core.up0_addr=128'h20010db8009900000000000000000001;
      force dut.core.up1_addr=128'h20010db8009900000000000000000002;
      force dut.core.up2_addr=128'h20010db8009900000000000000000003;
      force dut.core.up3_addr=128'h20010db8009900000000000000000004;
      force dut.core.up0_v6=1;
      force dut.core.up1_v6=1;
      force dut.core.up2_v6=1;
      force dut.core.up3_v6=1;
    end
    repeat(20) @(negedge net);
    rst=0;
    if(learn) begin
      win=0;
      set_tick(0);
      repeat(1000) @(negedge net);
      if(count!=1 || tries!=1 || dut.core.icmp6.waiting!==1) $fatal(1,"no NS");
      send_na(1);
      if(notices!=1 || dut.core.icmp6.waiting!==1 || dut.core.nbr.stale0!==0)
        $fatal(1,"multicast with S=1 ended resolution");
      send_na(0);
      if(notices!=2 || dut.core.icmp6.waiting!==0 || dut.core.nbr.stale0!==1)
        $fatal(1,"multicast with S=0 did not create provisional mapping");
      set_tick(1);
      if(count!=1) $fatal(1,"poll before retry");
      set_tick(2);
      repeat(1500) @(negedge net);
      if(tries!=1 || count!=2 || polls!=1 || nib!=0 || dut.core.client.res0!==8)
        $fatal(1,"lost poll under resolution guard");
      $display("MII IPv6 NA S=1 ignored, S=0 STALE, NTP mode 3 to 02:00:00:00:00:42 PASS");
      $finish;
    end
    for(win=0;win<2;win=win+1) begin
      for(n=0;n<64;n=n+1) set_tick(128*win+n);
      repeat(500) @(negedge net);
      if(tries!=32*(win+1) || count!=win+1 || nib!=0)
        $fatal(1,"window %d missed %d frames %d",win,tries,count);
      // Advance the eight divider rollovers and the expiry separately.
      repeat(8) begin
        dut.core.client.res_div=23'h7fffff;
        @(negedge net);
      end
      if(v6) dut.core.icmp6.timeout=32'h3ffffff;
      else dut.core.arp.tmo=32'h3ffffff;
      @(negedge net);
      set_tick(128*win+127);
    end
    $display("MII IPv%0d lookups=%0d frames=%0d",v6?6:4,tries,count);
    $finish;
  end
endmodule
