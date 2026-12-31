#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compose a proven client rank with both real FIFOs, UDP arbiter and collector."""
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent


def once(text, old, new):
    if text.count(old) != 1:
        raise ValueError(old)
    return text.replace(old, new)


def compose(text, family, signed):
    def extract(unit):
        rtl, = re.findall(r'^module '+unit+r'\b.*?^endmodule$', text, re.S | re.M)
        return rtl

    for unit, port, bus in [('client', 'pay'+family, 'cyF_tx'), ('uarbF', 'p1', 'cyF_rx'),
                            ('uarbF', 'payload', 'uyF_tx'), ('udpF_tx', 'payload', 'uyF_rx')]:
        wires, = re.findall(r'^  arty_top_core_'+unit.replace('F', family)+r' \w+\(.*?^  \);', text, re.S | re.M)
        for signal in ('data', 'valid', 'ready'):
            if f'.{port}_{signal}({bus.replace("F", family)}_{signal})' not in wires:
                raise ValueError(unit)
    fifo = extract('arty_top_txhdl_chan')
    fifo = once(fifo, 'input rx_ready', 'input rx_ready, output [1:0] initial_fill')
    fifo = once(fifo, 'reg head_v = 0;', 'reg head_v; assign initial_fill = {tail_v, head_v};')
    buffers = []
    for name, bus in [('first', 'cy'), ('second', 'uy')]:
        instance = f'arty_top_txhdl_chan #(.W(38)) {bus}{family}_chan('
        if text.count(instance) != 1:
            raise ValueError(bus)
        wires = text.split(instance)[1].split(');')[0]
        if '.clk(clk_net), .rst(rst_net)' not in wires:
            raise ValueError('channel clock')
        for side in ('tx', 'rx'):
            for signal in ('data', 'valid', 'ready'):
                port = side+'_'+signal
                if f'.{port}({bus}{family}_{port})' not in wires:
                    raise ValueError(port)
        block = once(fifo, 'arty_top_txhdl_chan', name+'_fifo')
        buffers.append(block)
    arb = extract('arty_top_core_uarb'+family)
    for field in ('st', 'gr'):
        arb = once(arb, field+" = 1'h0;", field+" = 1'h1;")
    udp = extract('arty_top_core_udp'+family+'_tx')
    udp = once(udp, "reg [2:0] st = 3'h0;", "reg [2:0] st = 3'h1;")
    udp = once(udp, 'input rst_net,', 'output published, input rst_net,')
    udp = once(udp, 'endmodule', 'assign published = is_req;\nendmodule')
    monitor = (HERE/'collect.svh').read_text().replace('FAMILY', family).replace('SIGNED_MODE', str(signed))
    return '\n'.join(['`undef FORMAL', *buffers, arb, udp, monitor])


def run(work, model, signed, fault=False):
    work.mkdir(parents=True)
    (work/'test.sv').write_text(model)
    script = f"""read_verilog -sv -noautowire test.sv
hierarchy -top collect
proc
flatten
opt_clean -purge
memory_map
opt -full
sat -timeout 120 -seq {133 if signed else 8} -prove checked 1"""
    with (work/'log').open('w') as stream:
        result = subprocess.run(['yosys', '-p', script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    expected = 'model found: FAIL' if fault else 'no model found: SUCCESS'
    log = (work/'log').read_text()
    if result.returncode or 'SAT proof finished - '+expected not in log:
        raise ValueError(log[-450:])
    print(work.name, 'rejected' if fault else 'PASS', flush=True)


def main(top, work):
    text = top.read_text()
    for family in ('4', '6'):
        for signed in (0, 1):
            model = compose(text, family, signed)
            run(work/f'v{family}_{signed}', model, signed)
        run(work/f'v{family}_signed_tight', once(model, '132 : 7;', '131 : 7;'), 1, True)
        plain = compose(text, family, 0)
        for name, old, new in [
            ('word', 'p1_data[37:6]', "32'd0"),
            ('block', 'assign take_p = (is_coll & payload_valid);', 'assign take_p = 0;'),
            ('short', '127 : 2;', '127 : 1;'),
            ('tight', '132 : 7;', '132 : 6;'),
        ]:
            run(work/f'v{family}_{name}', once(plain, old, new), 0, True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
