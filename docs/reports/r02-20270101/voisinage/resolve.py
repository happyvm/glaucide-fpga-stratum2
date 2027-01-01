#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local replay of cold off-link resolution. No interface or MII driver."""

import re
import subprocess
import sys
import tempfile
from pathlib import Path

BENCH = r"""
`timescale 1ns/1ps
module resolve_tb;
  reg clk_net=0, rst=1;
  wire rst_net=rst;
  always #10 clk_net=~clk_net;
  reg [31:0] tick=0;
  wire [95:0] time_rw={6'b0,tick,58'b0};
  reg v6;
  localparam PER_WINDOW=@@COUNT@@;
  // generated configuration, endpoints and their seven elastic channels
  @@DATAPATH@@
  integer base=0, win, n, reqs=0, done=0, failures=0, sent=0, ends=0, i=0;
  reg [255:0] words=0;
  wire header=v6 ? icmp6.req_valid : arp.hdr_valid;
  wire payload=v6 ? icmp6.out_valid : arp.out_payload_valid;
  wire [37:0] beat=v6 ? icmp6.out_data : arp.out_payload_data;
  wire pending=v6 ? icmp6.waiting : arp.wait_rw;
  always @(posedge clk_net) if(!rst) begin
    if (client.req4_valid || client.req6_valid || client.miss_valid)
      $fatal(1,"unexpected NTP output during cold resolution");
    if (client.fail) begin
      if(client.ix !== ((failures/8)%4) || tick !== (base+(failures%32)*2))
        $fatal(1,"unexpected miss at tick %0d, slot %d",tick,client.ix);
      failures=failures+1;
      if(client.give_up) done=done+1;
      if(client.give_up !== ((failures%8)==0)) $fatal(1,"abandon");
    end
    if (res_rx_ready || ndres_rx_ready) begin
      if (v6 ? ndres_rx_data !== gateway6 : res_rx_data !== gateway)
        $fatal(1,"wrong next hop");
      reqs=reqs+1;
    end
    if(header) begin
      if(i!=0 || tick !== (base+(sent%PER_WINDOW)*2)) $fatal(1,"header at %0d",tick);
      sent=sent+1;
    end
    if(payload) begin
      if(beat[5:2]!==4'hf || beat[0]!==1'b0) $fatal(1,"payload");
      words={words[223:0],beat[37:6]};
      i=i+1;
      if(beat[1]) begin
        if(v6) begin
          if(i!=8 || words[255:240]!==16'h8700 || words[191:64]!==gateway6)
            $fatal(1,"NS");
        end else if(i!=7 || words[175:160]!==16'h0001 || words[31:0]!==gateway)
          $fatal(1,"ARP");
        if(tick!==base+(ends%PER_WINDOW)*2) $fatal(1,"completion");
        ends=ends+1;
        i=0;
      end
    end
  end
  initial begin
    v6=$test$plusargs("v6");
    repeat(5) @(negedge clk_net);
    rst=0;
    for(win=0;win<8;win=win+1) begin
      base=win<7 ? 128*win : 768+4096;
      if(win>0) begin
        tick=base-1;
        repeat(64) @(negedge clk_net);
        if(failures!=32*win) $fatal(1,"early restart");
      end
      for(n=0;n<64;n=n+1) begin
        tick=base+n;
        repeat(64) @(negedge clk_net);
      end
      if(reqs!=PER_WINDOW*(win+1) || sent!=reqs || ends!=sent || failures!=32*(win+1) ||
          done!=4*(win+1) || pending!==1'b1) $fatal(1,"wrong window counts");
      @@REARM@@
      if(win>=6 || PER_WINDOW==1) begin
        // Check the last two timer cycles, independently of the poll cadence.
        if(v6) icmp6.timeout=32'h3fffffe;
        else arp.tmo=32'h3fffffe;
        @(negedge clk_net);
        if(pending!==1'b1) $fatal(1,"early expiry");
        @(negedge clk_net);
        if(pending!==1'b0) $fatal(1,"late expiry");
      end
    end
    $display("IPv%0d windows=8 lookups=%0d resolves=%0d headers=%0d complete=%0d give_up=%0d timer_end=PASS",
      v6?6:4,failures,reqs,sent,ends,done);
    $finish;
  end
endmodule
"""


REARM = r"""
      // A tick in this bench is only 64 NET cycles. Exercise the
      // complete guard transition by fast-forwarding the divider alone.
      if({client.res0,client.res1,client.res2,client.res3}!==16'h8888)
        $fatal(1,"guard was not shared");
      for(n=7;n>=0;n=n-1) begin
        client.res_div=23'h7ffffe;
        @(negedge clk_net);
        if(client.res_div!==23'h7fffff || client.res0!==n+1)
          $fatal(1,"premature decrement");
        @(negedge clk_net);
        if(client.res_div!==0 ||
           {client.res0,client.res1,client.res2,client.res3}!=={4{n[3:0]}})
          $fatal(1,"guard counter");
      end
"""


def datapath(code):
    """Keep the original generated connections. Tie off the unused edges."""
    core = code.split("module arty_top_core(", 1)[1].split("endmodule", 1)[0]
    blocks = []
    internal = {"clk_net", "rst", "rst_net", "time_rw"}
    for channel in ("res", "lk", "lr", "ndres", "ndlk", "ndr", "ndl"):
        end = core.index(f" {channel}_chan(")
        start = core.index(f" {channel}_tx_data;")
        blocks.append(
            core[core.rindex("  wire ", 0, start) : core.index("  );", end) + 4]
        )
        internal.update(re.findall(r"wire (?:\[.*?\] )?(\w+);", blocks[-1]))
    for mod in ("cfg", "client", "arp", "nbr", "icmp6"):
        name = f"arty_top_core_{mod}"
        ports = code.split(f"module {name}(", 1)[1].split(");", 1)[0]
        instance = core.split(f"  {name} ", 1)[1].split("  );", 1)[0]
        wires = dict(re.findall(r"\.(\w+)\((\w+)\)", instance))
        mapping = []
        for mode, msb, port in re.findall(
            r"(input|output) (?:\[(\d+):0\] )?(\w+)", ports
        ):
            wire = wires[port]
            width = int(msb or 0) + 1
            if mod == "cfg" and mode == "output":
                internal.add(wire)
                blocks.append(f"wire [{width - 1}:0] {wire};")
            if wire not in internal:
                if mode == "output":
                    wire = ""
                else:
                    wire = f"{width}'d{int(port.endswith('_ready'))}"
            if mod == "client" and re.fullmatch("up[0-3]_addr", port):
                wire = (
                    f"v6 ? 128'h20010db80099_0000_0000_0000_0000_000{port[2]} : {wire}"
                )
            if mod == "client" and re.fullmatch("up[0-3]_v6", port):
                wire = f"v6 | {wire}"
            mapping.append(f".{port}({wire})")
        blocks.append(f"{name} {mod} (" + ",\n".join(mapping) + ");")
    return "\n".join(blocks)


def main(top):
    private = Path("out").resolve()
    with tempfile.TemporaryDirectory(dir=private) as tmp:
        path = Path(tmp)
        code = top.read_text()
        guarded = "reg [22:0] res_div " in code
        if guarded != ("--before" not in sys.argv):
            raise ValueError("append --before only for the pre-guard source")
        bench = BENCH.replace("@@DATAPATH@@", datapath(code))
        bench = bench.replace("@@COUNT@@", "1" if guarded else "32")
        (path / "bench.sv").write_text(
            bench.replace("@@REARM@@", REARM if guarded else "")
        )
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "resolve_tb",
                "-o",
                "sim",
                str(top),
                "bench.sv",
            ],
            cwd=tmp,
            check=True,
            timeout=30,
        )
        for mode in ("+v4", "+v6"):
            subprocess.run(["vvp", "sim", mode], cwd=tmp, check=True, timeout=30)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
