#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all Ethernet and IP classifier outputs plus the remaining ICMPv6 producer."""
from pathlib import Path
import re
import sys
from channels import channels
from descriptors import check
from producers import miter, prove
from store import once


def configured(rtl, unit, lookup):
    text, names = miter(rtl, unit, lookup)
    inst, = re.findall(r'^  arty_top_core_'+unit+' '+unit+r'\(\n(.*?)^  \);', rtl, re.M | re.S)
    values = []
    for port, net in re.findall(r'\.(\w+)\((local_ll|local_gua|local_ip4|local_mac|sn_low)\)', inst):
        value, = re.findall(r'^  assign '+net+r" = (\d+'b[01]+);", rtl, re.M)
        values.append(f'({port} == {value})')
    if not values:
        raise ValueError(unit)
    return once(text, 'wire pre = ', 'wire pre = '+' && '.join(values)+' && '), names


def main(top, work):
    rtl = top.read_text()
    lookup = {item[0]:item for item in channels(rtl)}
    for unit in ('eth_rx', 'ipv4_rx', 'ipv6_rx'):
        text, names = configured(rtl, unit, lookup)
        for sub in sorted(set(re.findall(r'^  (arty_top_\w+) ', text, re.M))):
            module, = re.findall(r'^module '+sub+r'\b.*?^endmodule$', rtl, re.M | re.S)
            text += '\n'+module
        prove(work/unit, (text, names))
    text, (name,) = configured(rtl, 'icmp6', lookup)
    guard = """(* keep *) wire domain = pre;
wire f_local = target == local_ll || target == local_gua;
wire f_source = solicitation ? (dst == local_ll || dst == local_gua) : f_local;
(* keep *) wire invariant = fits_ie6r && (!ck1 || !own || f_local) &&
    (!(ck2 || ck3 || generating) || f_source);
"""
    text = once(text, 'endmodule', guard+'endmodule')
    check(work/name, name, text)
    check(work/'source', name, once(text, 'dst <= gen_src;', 'dst <= target;'), True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
