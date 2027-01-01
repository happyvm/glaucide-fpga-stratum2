// SPDX-License-Identifier: Apache-2.0
// Drive identical local transactions into two complete generated SFD servers.
module compare;
    reg clk_net=0, rst_net=1;
    wire rst=rst_net;
    reg ipv6, header=0, beat=0;
    reg [432:0] meta=0;
    reg [37:0] data=0;
    wire [432:0] meta4_data=meta, meta6_data=meta;
    wire [37:0] req4_data=data, req6_data=data;
    wire meta4_valid=header && !ipv6, meta6_valid=header && ipv6;
    wire req4_valid=beat && !ipv6, req6_valid=beat && ipv6;
    reg [95:0] time_rw={64'h1234567800000000,32'd0};
    wire synced=1, kod_enable=1;
    wire [7:0] stratum=2, precision=8'hee;
    wire [31:0] ref_id=1, ref_id6=2, root_delay=3, root_disp=4;
    wire [63:0] ref_ts=5, tx_latency=1000, hash_key=0;
    wire [15:0] rate_limit=0, leak=0;
    wire [127:0] tx_stamp=0;
    wire [11:0] stamp_tag=0;
    reg reply_ready=1, reply_meta_ready=1;
    wire [352:0] ma,mb;
    wire [37:0] da,db;
    wire [3:0] aa,ab,xa,xb;
    wire ha,hb,va,vb,ta,tb;
    gold a(.meta4_ready(aa[0]),.meta6_ready(aa[1]),.req4_ready(aa[2]),.req6_ready(aa[3]),
           .reply_meta_data(ma),.reply_meta_valid(ha),.reply_data(da),.reply_valid(va),
           .compare_t3(ta),.debug_xleave(xa),.*);
    trial b(.meta4_ready(ab[0]),.meta6_ready(ab[1]),.req4_ready(ab[2]),.req6_ready(ab[3]),
            .reply_meta_data(mb),.reply_meta_valid(hb),.reply_data(db),.reply_valid(vb),
            .compare_t3(tb),.debug_xleave(xb),.*);
    integer f, out, n, family, len, size, i, j, count, heads;
    integer cycles=0, stalled=0, t3wait=0, sent=0, seen=0;
    reg [31:0] word_in;
    reg [63:0] rx;
    task automatic tick;
        begin
            #2;
            if ({aa,ma,ha,va,ta,xa} !== {ab,mb,hb,vb,tb,xb} ||
                {a.st,a.k} !== {b.st,b.k}) $fatal(1,"control at %0d",cycles);
            if ((va || a.is_out) && (da !== db || ^da === 1'bx))
                $fatal(1,"payload at %0d",cycles);
`ifdef WRITES
            if (da !== db) $fatal(1,"idle bus at %0d",cycles);
`endif
            if (header && !aa[ipv6]) $fatal(1,"metadata");
            if (beat && !aa[2+ipv6]) $fatal(1,"input word");
            if (ha) begin
                if (!reply_meta_ready || ma[15:0] !== size || ma[352] !== ipv6) $fatal(1,"reply metadata");
                heads=heads+1;
            end
            if (a.is_out && !reply_ready) begin
                stalled=stalled+1;
                if (a.k == 40) t3wait=t3wait+1;
            end
            if (va) begin
                if (!reply_ready || heads!=1 || da[5:0] !== {4'hf,count+4==size,1'b0})
                    $fatal(1,"framing");
                $fwrite(out,"%08x",da[37:6]);
                count=count+4;
                sent=sent+1;
            end
            clk_net=1; #2; clk_net=0;
            cycles=cycles+1;
            time_rw=time_rw+96'h5600000000;
        end
    endtask
    initial begin
        f=$fopen("vectors.txt","r"); out=$fopen("received.txt","w");
        if (!f || !out) $fatal(1,"open");
        ipv6=0;
        repeat (3) tick();
        rst_net=0;
        repeat (2050) tick();
        while ($fscanf(f,"%d %d %d %h",family,len,size,rx)==4) begin
            ipv6=family;
            count=0; heads=0;
            meta={ipv6,128'd11,128'd22,16'd40000,16'd123,len[15:0],48'd33,rx,16'd0};
            header=1; tick(); header=0;
            for (i=0;i<len;i=i+4) begin
                if ($fscanf(f,"%h",word_in)!=1) $fatal(1,"truncated");
                if ((i+seen)%9==0) tick();
                data={word_in,4'hf,i+4==len,1'b0};
                beat=1; tick(); beat=0;
            end
            j=0;
            while (!a.is_idle) begin
                if (j>6000) $fatal(1,"timeout");
                reply_meta_ready=(seen%3==0 || j%5==4);
                reply_ready=(seen%3==0 || j%4==3);
                tick();
                j=j+1;
            end
            if (count!=size || heads!=1) $fatal(1,"reply %0d len %0d expected %0d",seen,count,size);
            $fwrite(out,"\n");
            seen=seen+1;
        end
        if (!$feof(f) || seen<100 || t3wait<10) $fatal(1,"coverage");
        $display("PASS cycles=%0d requests=%0d words=%0d stalled=%0d t3wait=%0d",
                 cycles,seen,sent,stalled,t3wait);
        $finish;
    end
endmodule
