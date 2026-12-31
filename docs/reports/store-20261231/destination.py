#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Relate arbitrary IPv6 headers to their decoded class at the actual consumer."""
from pathlib import Path
import re
import subprocess
import sys
from channels import channels
from store import once


def miter(rtl):
    unit = 'arty_top_core_ipv6_rx_core'
    core, = re.findall(r'^module '+unit+r'\(.*?^endmodule$', rtl, re.M | re.S)
    code, = [item[3] for item in channels(rtl) if item[0]=='h']
    regs = re.findall(r'^  reg (?:\[\d+:0\] )?(\w+) = ', core, re.M)
    if len(regs)!=15:
        raise ValueError(regs)
    header = core.split(');',1)[0]
    ports = re.findall(r'(input|output) (\[\d+:0\] )?(\w+)', header)
    lines = []
    tests = []
    pins = {'a':[], 'b':[]}
    for direction, width, name in ports:
        if direction == 'input':
            lines.append(f'input {width}{name}')
        else:
            expr = f'a_{name} == b_{name}'
            if name.endswith('_data'):
                expr = f'!a_{name[:-5]}_valid || '+expr
            tests.append('('+expr+')')
        for side in pins:
            actual = name if direction == 'input' else side+'_'+name
            if name == 'head_data':
                actual = 'h_tx_data' if side=='a' else 'h_rx_data'
            pins[side].append(f'.{name}({actual})')
    total = sum(int(n or 0)+1 for n in re.findall(r'^  reg (?:\[(\d+):0\] )?\w+ = ', core, re.M))
    core = once(core, '  input rst_net,', f'  output [{total-1}:0] state, input rst_net,')
    core = once(core, 'endmodule', 'assign state = {'+', '.join(regs)+'};\nendmodule')
    text = core+'\nmodule miter('+', '.join(lines)+', output same, output ok, output configured);\n'
    values = []
    for pin, net in [('ll','local_ll'), ('gua','local_gua'), ('sn','sn_low')]:
        value, = re.findall(r'^  assign '+net+r" = (\d+'b[01]+);", rtl, re.M)
        values.append(f'({pin} == {value})')
    text += 'assign configured = '+' && '.join(values)+';\n'
    text += """wire [417:0] h_tx_data = head_valid ? head_data : 0;
wire [417:0] h_rx_data;
wire h_rx_valid = head_valid;
"""+code+'assign h_compact_rx_data = h_compact_tx_data;\n'
    for side in pins:
        text += f'wire [{total-1}:0] {side}_state;\n'
        for direction, width, name in ports:
            if direction == 'output':
                text += f'wire {width}{side}_{name};\n'
        text += f'{unit} {side}(.state({side}_state), '+', '.join(pins[side])+');\n'
    return text+'assign same = a_state == b_state;\nassign ok = same && '+' && '.join(tests)+';\nendmodule\n'


def main(top, work):
    text = miter(top.read_text())
    for name, old, new in [('reference','',''), ('class',"2'd3 : 2'd0;", "2'd2 : 2'd0;"),
                            ('payload','h_tx_data[33:0]',"{h_tx_data[33:1],1'b0}")]:
        run = work/name
        run.mkdir(parents=True)
        (run/'test.sv').write_text(once(text, old, new) if old else text)
        script = """read_verilog -sv -noautowire test.sv
hierarchy -top miter
proc
flatten
opt -full
check -assert
sat -timeout 90 -seq 1 -set configured 1 -prove ok 1
setattr -unset init w:*
sat -timeout 90 -seq 2 -set configured 1 -set-at 1 same 1 -prove ok 1
"""
        with (run/'log').open('w') as stream:
            r = subprocess.run(['yosys','-p',script], cwd=run, stdout=stream, stderr=subprocess.STDOUT)
        log = (run/'log').read_text()
        answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
        if r.returncode or len(answers)!=2 or answers[1] != ('FAIL' if old else 'SUCCESS') or (
                not old and answers[0]!='SUCCESS'):
            raise ValueError((run, answers, log[-300:]))
        print('IPv6', name, 'rejected' if old else 'PASS', flush=True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
