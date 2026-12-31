#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bind TX arbiter port three to the actual idle producer and its channel."""
from pathlib import Path
import re
import sys
from serializer import check

HERE = Path(__file__).resolve().parent


def main(top, work):
    text = top.read_text()

    def module(name):
        rtl, = re.findall(r'^module ' + name + r'[ (].*?(?=^endmodule$)', text, re.S | re.M)
        return rtl

    name = 'arty_top_core_tx_arb'
    core = module('arty_top_core')
    idle = module('arty_top_core_idle_h3')
    chan = module('arty_top_txhdl_chan')
    header, = re.findall(r'^  arty_top_txhdl_chan #\(\.W\(64\)\) h3_chan\(.*?^  \);', core, re.S | re.M)
    producer, = re.findall(r'^  arty_top_core_idle_h3 idle_h3\(.*?^  \);', core, re.S | re.M)
    if core.count('.h3_valid(h3_rx_valid)') != 1 or core.count('.h3_ready(h3_rx_ready)') != 1:
        raise ValueError('stale port mapping')
    arb = module(name).replace('input h3_valid,', '')
    wires = """
  wire h3_tx_valid, h3_rx_valid, h3_tx_ready;
  wire [63:0] h3_tx_data, h3_rx_data;
  wire h3_rx_ready = h3_ready;
  wire h3_valid = h3_rx_valid;
"""
    # Declare the internal valid before its first use.
    arb = arb.replace('  reg st =', wires + header + '\n' + producer + '\n  reg st =')
    model = '`undef FORMAL\n' + idle + 'endmodule\n' + chan + 'endmodule\n' + arb
    model += (HERE/'rotation.svh').read_text()
    check(work/'prove', name, model, 'prove')
    check(work/'cover', name, model, 'cover', 4)
    for label, src, dst in [
        ('stuck', 'rr <= winner;', 'rr <= rr;'),
        ('extra', 'assign out_valid = off;', "assign out_valid = 1'b1;"),
        ('tight', 'passed + ended <= 5', 'passed + ended <= 4'),
    ]:
        if model.count(src) != 1:
            raise ValueError(src)
        check(work/label, name, model.replace(src, dst), 'bmc')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
