#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the state at the eleventh accepted word despite arbitrary competing frames."""
from pathlib import Path
import re
import sys

from arbiter import run
from collect import once

HERE = Path(__file__).resolve().parent


def model(top, family):
    def module(name):
        rtl, = re.findall(r'^module '+name+r'\b.*?^endmodule$', top, re.S | re.M)
        return rtl
    width, = re.findall(r'arty_top_txhdl_chan #\(\.W\((\d+)\)\) uq'+family+r'_chan\(', top)
    for side in ('tx', 'rx'):
        for pin in ('valid', 'ready'):
            net = f'uq{family}_{side}_{pin}'
            for port in (side, 'req'):
                if top.count(f'.{port}_{pin}({net})') != 1:
                    raise ValueError(net)
    fifo = module('arty_top_txhdl_chan')
    fifo = once(fifo, 'parameter W = 1', 'parameter W = 38')
    fifo = once(fifo, 'input rx_ready', 'input rx_ready, output has_end, output full')
    fifo = once(fifo, 'endmodule', '''assign has_end = (head_v && head[1]) || (tail_v && tail[1]);
assign full = tail_v;
endmodule''')
    arb = module('arty_top_core_uarb'+family)
    arb = once(arb, 'input rst_net,', 'output owned, input rst_net,')
    arb = once(arb, 'endmodule', 'assign owned = is_pay && gr;\nendmodule')
    udp = module('arty_top_core_udp'+family+'_tx')
    udp = once(udp, 'input rst_net,', 'output collecting, input end_ip, input rst_net,')
    udp = once(udp, 'endmodule', 'assign collecting = is_coll;\nendmodule')
    # Enlarge the environment: the current IP transfer can last any
    # number of accepted words, including just one.
    end, = re.findall(r'^  assign o_last = .*?;$', udp, re.M)
    udp = once(udp, end, '  assign o_last = end_ip;')
    bench = (HERE/'entry.svh').read_text().replace('FAMILY', family).replace('HEADER', width)
    return '\n'.join(['`undef FORMAL', fifo, arb, udp, bench])


def main(source, work):
    top = source.read_text()
    for family in ('4', '6'):
        text = model(top, family)
        for task in ('prove', 'cover'):
            run(work/family/task, 'entry', text, task)
        for name, old, new in [
            ('owner', 'assign owned = is_pay && gr;', 'assign owned = is_pay && !gr;'),
            ('short', 'prefix == 10', 'prefix == 2'),
            ('stall', 'assign take_p = (is_coll & payload_valid);',
             'assign take_p = (is_coll & payload_valid & ip_payload_ready);'),
        ]:
            run(work/family/name, 'entry', once(text, old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
