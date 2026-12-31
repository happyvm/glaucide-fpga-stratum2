#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sequential representability of UDP receive descriptors and ICMPv6 routing."""
from pathlib import Path
import re
import sys
from channels import channels
from descriptors import check
from producers import miter
from store import once


def address(rtl, signal):
    ll, = re.findall(r"^  assign local_ll = (128'b[01]+);", rtl, re.M)
    gua, = re.findall(r"^  assign local_gua = (128'b[01]+);", rtl, re.M)
    return f'({signal} == {ll} || {signal} == {gua})'


def forward(rtl, lookup):
    text, names = miter(rtl, 'unreachable6', lookup)
    if sorted(names) != ['ic6r', 'open6m']:
        raise ValueError(names)
    # While the first word waits, the metadata stays at the FIFO head.
    guard = f"""(* keep *) wire domain = pre && (!ports || meta_valid);
(* keep *) wire invariant = fits_ic6r && fits_open6m &&
    (!(closed || pending) || {address(rtl, 'tx_src')});
"""
    return once(text, 'endmodule', guard+'endmodule')


def udp(rtl, lookup, family):
    unit = 'udp4_rx_native_core' if family == '4' else 'udp6_rx_core'
    text, = re.findall(r'^module arty_top_core_'+unit+r'\(.*?(?=^endmodule$)', rtl, re.M | re.S)
    in_name = 'u4m' if family == '4' else 'open6m'
    out_name = 'n'+family+'m'
    for name in (in_name, out_name):
        _, width, _, code, *_ = lookup[name]
        text += f'wire [{width-1}:0] {name}_rx_data; wire {name}_rx_valid=1;\n'
        text += f'wire [{width-1}:0] {name}_tx_data;\n'+code
    if family == '4':
        adapter, = re.findall(r'^module arty_top_core_udp4_rx_metadata\(.*?^endmodule$',
                              rtl, re.M | re.S)
        for link in ['assign m_rx_data = m_tx_data;', 'assign m_rx_valid = meta_valid;',
                     '.out_data(m_tx_data)', '.meta_data(m_rx_data)']:
            if link not in rtl:
                raise ValueError(link)
        text = adapter+'\n'+once(text, 'input [432:0] meta_data', 'input [487:0] original')
        text += """wire [432:0] meta_data;
arty_top_core_udp4_rx_metadata adapter(.clk_net(clk_net), .rst_net(rst_net), .rst(rst),
    .inp_data(original), .inp_valid(meta_valid), .out_ready(meta_ready), .out_data(meta_data));
assign u4m_tx_data = original;
"""
        ip, = re.findall(r"^  assign local_ip4 = (32'b[01]+);", rtl, re.M)
        valid = f'!family && src[127:32] == 0 && dst == {ip}'
    else:
        text += 'assign open6m_tx_data = meta_data;\n'
        valid = 'family && '+address(rtl, 'dst')
    return text+f"""assign {out_name}_tx_data = out_meta_data;
(* keep *) wire domain = !meta_valid ||
    {in_name}_unpack({in_name}_compact_tx_data,1) == {in_name}_tx_data;
(* keep *) wire sends_{out_name} = out_meta_valid;
(* keep *) wire invariant = (st == 0 || ({valid})) &&
    (st < 3 || st > 6 || (len >= 9 && len <= 1518)) &&
    (!out_meta_valid || {out_name}_unpack({out_name}_compact_tx_data,1) == out_meta_data);
endmodule
"""


def main(top, work):
    rtl = top.read_text()
    lookup = {item[0]:item for item in channels(rtl)}
    text = forward(rtl, lookup)
    for name in ('ic6r','open6m'):
        check(work/name, name, text)
    check(work/'source', 'ic6r', once(text, 'tx_src <= meta_data[359:232];',
                                    'tx_src <= meta_data[487:360];'), True)
    for family in '46':
        text = udp(rtl, lookup, family)
        name = 'n'+family+'m'
        check(work/name, name, text)
        check(work/(name+'-length'), name, once(text, "ulen <= 16'h5ee", "ulen <= 16'hfff"), True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
