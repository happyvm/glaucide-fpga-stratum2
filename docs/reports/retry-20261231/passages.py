#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Bound IP requests ahead of a newly published UDP datagram."""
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

    bench = (HERE/'passages.svh').read_text().replace('FAMILY', family)
    for bus, port, width in [('utFr', 'r1', 'UW'), ('utFp', 'p1', None), ('aFr', 'req', 'AW')]:
        bus = bus.replace('F', family)
        size, = re.findall(r'arty_top_txhdl_chan #\(\.W\((\d+)\)\) '+bus+r'_chan\(', top)
        if width:
            bench = bench.replace(width, size)
        elif int(size) != 38:
            raise ValueError(bus)
        for side in ('tx', 'rx'):
            for pin in ('valid', 'ready'):
                net = f'{bus}_{side}_{pin}'
                other = 'ip_payload' if port == 'p1' else 'ip_req' if port == 'r1' else 'req'
                source = port if (side == 'tx') == (port == 'req') else other
                for field in (side, source):
                    if top.count(f'.{field}_{pin}({net})') != 1:
                        raise ValueError(net)
    fifo = module('arty_top_txhdl_chan')
    fifo = once(fifo, 'input rx_ready', 'input rx_ready, output marked')
    fifo = once(fifo, 'endmodule', '''assign marked = (head_v && head[0]) || (tail_v && tail[0]);
endmodule''')
    return '\n'.join(['`undef FORMAL', fifo, module('arty_top_core_arb'+family), bench])


def main(source, work):
    top = source.read_text()
    for family in ('4', '6'):
        text = model(top, family)
        for task in ('prove', 'cover'):
            run(work/family/task, 'passages', text, task)
        for name, old, new in [
            ('tight', 'earlier < 3', 'earlier < 2'),
            ('short', 'phase == 3 && end_word', 'phase >= 2 && end_word'),
            ('lost', 'grant && q[0]', "1'b0"),
        ]:
            run(work/family/name, 'passages', once(text, old, new), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
