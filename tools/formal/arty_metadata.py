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


def dad_sources(rtl):
    """The three control queues acquired one source bit together."""
    widths = {name: int(width) for name, width in re.findall(
        r"  // (ie6r|ic6r|a6r): 336 -> (\d+) bits per slot\n", rtl)}
    legacy = {"ie6r": 194, "ic6r": 194, "a6r": 195}
    if widths == legacy:
        return False
    if widths != {name: width + 1 for name, width in legacy.items()}:
        raise ValueError(f"inconsistent IPv6 control channels: {widths}")
    return True


def domains(rtl, *, require_dad=False):
    def constant(name, width):
        value, = re.findall(rf"assign {name} = {width}'b([01]+);", rtl)
        return int(value, 2)

    v4 = constant("local_ip4", 32)
    ll = constant("local_ll", 128)
    gua = constant("local_gua", 128)
    sn = 0xff0200000000000000000001ff000000 | constant("sn_low", 24)
    mac = constant("local_mac", 48)
    sn_mac = 0x3333ff000000 | constant("sn_low", 24)
    yield f"wire [127:0] local_ll = 128'h{ll:x};"
    yield f"wire [127:0] local_gua = 128'h{gua:x};"
    yield f"wire [127:0] solicited_node = 128'h{sn:x};"
    yield f"wire [127:0] v4 = 128'h{v4:x};"
    yield f"wire [127:0] v6 = use_ll ? 128'h{ll:x} : 128'h{gua:x};"
    # x[544] is independent of every other bit of the three TX descriptors.
    # Exercise :: for any length, hop limit and arbiter selection.
    source = "x[544] ? 128'd0 : v6" if dad_sources(rtl) or require_dad else "v6"
    yield f"wire [127:0] control_src = {source};"
    yield "wire [127:0] all_nodes = 128'hff020000000000000000000000000001;"
    # Older generated profiles admitted only solicited-node multicast.
    group = "(nd ? solicited_node : all_nodes)" if "function [2:0] h_destination_class" in rtl else "solicited_node"
    yield f"wire [127:0] icmp_dst = multicast ? {group} : v6;"
    yield "wire [127:0] local_ip = family ? v6 : v4;"
    yield "wire [15:0] length = signed_pkt ? 16'd68 : 16'd48;"
    yield "wire [7:0] hop = nd ? 8'd255 : 8'd64;"
    yield "wire [7:0] proto = udp ? 8'd17 : 8'd58;"
    yield f"wire [47:0] local_mac = 48'h{mac:x};"
    yield "wire [47:0] eth4_dst = multicast ? 48'hffffffffffff : local_mac;"
    yield f"wire [47:0] eth6_dst = multicast ? (nd ? 48'h{sn_mac:x} : 48'h333300000001) : local_mac;"
    yield "wire [15:0] udp_length = length + 16'd8;"
    yield "wire [7:0] ip4_proto = udp ? 8'd17 : 8'd1;"


def packets():
    for name, dst, et in [("arpm", "eth4_dst", "0806"), ("v4m", "eth4_dst", "0800"),
                          ("v6m", "eth6_dst", "86dd")]:
        yield name, f"{dst}, x[111:64], 16'h{et}, multicast, x[63:0], x[544:529]"
    for name, et in [("h0", "0806"), ("h1", "0800"), ("h2", "86dd")]:
        yield name, f"x[47:0], 16'h{et}"
    yield "i4m", "x[175:144], v4[31:0], 8'd1, x[143:128], x[127:80], x[79:72], x[63:0], x[544:529]"
    yield "u4m", "96'b0, x[400:369], v4, 8'd17, x[264:193], 1'b0, x[63:0], x[544:529], 71'b0"
    # Keep IP lengths and quotes unrestricted before the UDP length check.
    yield "i6m", "x[400:273], icmp_dst, 8'd58, x[136:65], multicast, x[63:0], x[544:529]"
    yield "u6m", "x[528:401], v6, 8'd17, x[264:193], 1'b0, x[191:128], x[544:529], x[127:57]"
    yield "open6m", "1'b1, x[415:288], v6, 32'b0, x[127:0], x[544:529]"
    # UDP RX, then NTP server/client routing and merge. All 11-bit lengths
    # are included, even ones that cannot pass the MTU check.
    for family, prefix in [("4", "1'b0, 96'b0, x[319:288], v4"),
                           ("6", "1'b1, x[415:288], v6")]:
        for route in ["n", "s", "c"]:
            dport = "16'd123" if route == "s" else "x[143:128]"
            yield route + family + "m", f"{prefix}, x[159:144], {dport}, 5'b0, x[122:0], x[544:529]"
    yield "cm", "family, x[415:288], local_ip, x[159:128], 5'b0, x[122:0], x[544:529]"
    yield "rm", "family, x[351:224], local_ip, x[95:48], 16'd123, x[31:16], length"
    yield "ie4r", "x[95:16], 8'd1, x[15:0]"
    yield "ut4r", "x[95:16], 8'd17, udp_length"
    yield "a4r", "x[95:16], ip4_proto, x[15:0]"
    for family, prefix in [("4", "x[127:48]"), ("6", "x[351:176], v6")]:
        yield "q" + family, f"{prefix}, 16'd123, x[31:16], length"
        yield "cq" + family, f"{prefix}, x[47:32], 16'd123, length"
        yield "uq" + family, f"{prefix}, x[47:16], length"
    for name, next_header in [("ie6r", "8'd58"), ("ic6r", "8'd58"),
                              ("ut6r", "8'd17"), ("a6r", "proto")]:
        plen = "udp_length" if name == "ut6r" else "x[23:8]"
        src = "v6" if name == "ut6r" else "control_src"
        yield name, f"x[335:160], {src}, {next_header}, {plen}, hop"


def harness(rtl, *, require_dad=False):
    pattern = r"  // (\w+): (\d+) -> (\d+) bits per slot\n(.*?)\x60ifdef CHECK_METADATA"
    blocks = re.findall(pattern, rtl, re.S)
    expected = dict(packets())
    if sorted(row[0] for row in blocks) != sorted(expected):
        raise ValueError("unexpected set of compact channels")
    yield """module check(input [544:0] x, input use_ll, multicast, family,
             signed_pkt, nd, udp, valid, output ok);"""
    yield from domains(rtl, require_dad=require_dad)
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
    # The unvalidated destination is the low 128 bits of the IPv6 prefix
    # data field. The extra bit distinguishes link-local all-nodes from a miss.
    full, width, block = re.findall(
        r"  // IPv6 prefix: (\d+) -> (\d+) bits, preserving the destination class.\n(.*?)\x60ifdef CHECK_METADATA",
        rtl, re.S)[0]
    four = "function [2:0] h_destination_class" in rtl
    if (int(full), int(width)) != (418, 293 if four else 292):
        raise ValueError("unexpected IPv6 prefix layout")
    yield "wire [417:0] h_tx_data = x[417:0];"
    yield "wire [417:0] h_rx_data;"
    yield "wire h_rx_valid = valid;"
    yield block
    yield f"assign h_compact_rx_data = valid ? h_compact_tx_data : {width}'b0;"
    yield "wire [127:0] before_dst = h_tx_data[161:34], after_dst = h_rx_data[161:34];"
    yield "wire [2:0] before_class = {before_dst == local_ll, before_dst == local_gua, before_dst == solicited_node};"
    yield "wire [2:0] after_class = {after_dst == local_ll, after_dst == local_gua, after_dst == solicited_node};"
    if four:
        checks.append("(!valid || ((before_dst == all_nodes) == (after_dst == all_nodes)))")
    checks.append("(!valid ? h_rx_data == 0 : (before_class == after_class && "
                  "(!(|before_class) || before_dst == after_dst) && "
                  "h_rx_data[417:162] == h_tx_data[417:162] && h_rx_data[33:0] == h_tx_data[33:0]))")
    yield "assign ok = " + " &&\n".join(checks) + ";"
    yield "endmodule"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("verilog", type=Path, help="compact split-clock arty_top.v")
    parser.add_argument("--require-dad", action="store_true",
                        help="include :: even if all three codecs have the legacy width")
    args = parser.parse_args()
    source = args.verilog.read_text()
    with tempfile.TemporaryDirectory() as work:
        Path(work, "check.v").write_text("\n".join(harness(source, require_dad=args.require_dad)))
        subprocess.run(["yosys", "-q", "-p", "read_verilog -noautowire check.v; "
                        "prep -top check; sat -verify -prove ok 1"], cwd=work, check=True)
    print(f"PASS: {len(dict(packets()))} exact metadata codecs and IPv6 prefix admission, valid and idle outputs")
