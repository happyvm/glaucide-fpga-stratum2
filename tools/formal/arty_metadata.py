#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the generated Arty metadata codecs for their producers' packet domains.

Construct legal inputs independently in TxHDL field order (most significant
first). All other bits are unconstrained. Each equality concerns a single
channel, so sharing symbolic inputs between channels is sufficient. FIFO
ordering and the zero output when invalid are checked by arty_channel.sh.
"""
import argparse
from pathlib import Path
import re
import subprocess
import tempfile


def domains(rtl):
    def constant(name, width):
        value, = re.findall(rf"assign {name} = {width}'b([01]+);", rtl)
        return int(value, 2)

    v4 = constant("local_ip4", 32)
    ll = constant("local_ll", 128)
    gua = constant("local_gua", 128)
    sn = 0xff0200000000000000000001ff000000 | constant("sn_low", 24)
    yield f"wire [127:0] v4 = 128'h{v4:x};"
    yield f"wire [127:0] v6 = use_ll ? 128'h{ll:x} : 128'h{gua:x};"
    yield f"wire [127:0] icmp_dst = multicast ? 128'h{sn:x} : v6;"
    yield "wire [127:0] local_ip = family ? v6 : v4;"
    yield "wire [15:0] length = signed_pkt ? 16'd68 : 16'd48;"
    yield "wire [7:0] hop = nd ? 8'd255 : 8'd64;"
    yield "wire [7:0] proto = udp ? 8'd17 : 8'd58;"


def packets():
    # Keep IP lengths and quotes unrestricted before the UDP length check.
    yield "i", "x[528:401], icmp_dst, 8'd58, x[264:193], multicast, x[191:64], 64'b0"
    yield "i6m", "x[400:273], icmp_dst, 8'd58, x[136:65], multicast, x[63:0]"
    yield "u6m", "x[528:401], v6, 8'd17, x[264:193], 1'b0, x[191:0]"
    yield "open6m", "1'b1, x[415:288], v6, 32'b0, x[127:0]"
    # UDP RX, then NTP server/client routing and merge. All 11-bit lengths
    # are included, even ones that cannot pass the MTU check.
    for family, prefix in [("4", "1'b0, 96'b0, x[319:288], v4"),
                           ("6", "1'b1, x[415:288], v6")]:
        for route in ["n", "s", "c"]:
            dport = "16'd123" if route == "s" else "x[143:128]"
            yield route + family + "m", f"{prefix}, x[159:144], {dport}, 5'b0, x[122:0]"
    yield "cm", "family, x[415:288], local_ip, x[159:128], 5'b0, x[122:0]"
    yield "rm", "family, x[351:224], local_ip, x[95:48], 16'd123, x[31:16], length"
    for family, prefix in [("4", "x[127:48]"), ("6", "x[351:176], v6")]:
        yield "q" + family, f"{prefix}, 16'd123, x[31:16], length"
        yield "cq" + family, f"{prefix}, x[47:32], 16'd123, length"
        yield "uq" + family, f"{prefix}, x[47:16], length"
    for name, next_header in [("ie6r", "8'd58"), ("ic6r", "8'd58"),
                              ("ut6r", "8'd17"), ("a6r", "proto")]:
        yield name, f"x[335:160], v6, {next_header}, x[23:8], hop"


def harness(rtl):
    pattern = r"  // (\w+): (\d+) -> (\d+) bits per slot\n(.*?)\x60ifdef CHECK_METADATA"
    blocks = re.findall(pattern, rtl, re.S)
    expected = dict(packets())
    if sorted(row[0] for row in blocks) != sorted(expected):
        raise ValueError("unexpected set of compact channels")
    yield """module check(input [528:0] x, input use_ll, multicast, family,
             signed_pkt, nd, udp, valid, output ok);"""
    yield from domains(rtl)
    checks = []
    for name, full, width, block in blocks:
        if int(width) >= int(full):
            raise ValueError(f"{name} did not shrink")
        yield f"wire [{int(full)-1}:0] {name}_tx_data = {{{expected[name]}}};"
        yield f"wire [{int(full)-1}:0] {name}_rx_data;"
        yield f"wire {name}_rx_valid = valid;"
        yield block
        yield f"assign {name}_compact_rx_data = valid ? {name}_compact_tx_data : {width}'b0;"
        checks.append(f"({name}_rx_data == (valid ? {name}_tx_data : {full}'b0))")
    yield "assign ok = " + " &&\n".join(checks) + ";"
    yield "endmodule"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verilog", type=Path, help="compact split-clock arty_top.v")
    source = parser.parse_args().verilog.read_text()
    with tempfile.TemporaryDirectory() as work:
        Path(work, "check.v").write_text("\n".join(harness(source)))
        subprocess.run(["yosys", "-q", "-p", "read_verilog -noautowire check.v; "
                        "prep -top check; sat -verify -prove ok 1"], cwd=work, check=True)
    print(f"PASS: {len(dict(packets()))} metadata codecs, valid and idle outputs")
