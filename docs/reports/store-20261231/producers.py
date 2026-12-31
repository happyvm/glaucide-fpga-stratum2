#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that each emitted descriptor fits its actual codec at selected boundaries."""
from pathlib import Path
import re
import subprocess
import sys
from channels import channels
from store import once

UNITS = ('arp', 'ipv4_tx', 'ipv6_tx', 'icmp4', 'demux4', 'demux6', 'cmerge',
         'route', 'uarb4', 'uarb6', 'arb4', 'arb6', 'client')


def miter(rtl, unit, lookup):
    module = 'arty_top_core_'+unit
    text, = re.findall(r'^module '+module+r'\(.*?(?=^endmodule$)', rtl, re.M | re.S)
    inst, = re.findall(r'^  '+module+r' '+unit+r'\(\n(.*?)^  \);', rtl, re.M | re.S)
    ins, outs = [], {}
    for port, name, direction in re.findall(r'\.(\w+)_data\((\w+)_(tx|rx)_data\)', inst):
        if name not in lookup:
            continue
        if f'.{port}_valid({name}_{direction}_valid)' not in inst:
            raise ValueError(port)
        _, full, _, code, *_ = lookup[name]
        text += f'wire [{full-1}:0] {name}_rx_data; wire {name}_rx_valid=1;\n'
        text += f'wire [{full-1}:0] {name}_tx_data = {port}_data;\n'+code
        term = f'(!{port}_valid || {name}_unpack({name}_compact_tx_data,1) == {port}_data)'
        if direction == 'rx':
            ins.append(term)
        else:
            outs[name] = (port, term)
    if unit.startswith('demux'):
        ins.append('(!meta_valid || meta_data[159:144] == 123 || meta_data[159:158] == 3)')
    if unit == 'client':
        for name in ('local_ll', 'local_gua'):
            if f'.{name}({name})' not in inst:
                raise ValueError(name)
            value, = re.findall(r'^  assign '+name+r" = (128'b[01]+);", rtl, re.M)
            ins.append(f'({name} == {value})')
    if not outs:
        raise ValueError(unit)
    given = ' && '.join(ins) or "1'b1"
    text += '(* keep *) wire pre = '+given+';\n'
    for name, (port, term) in outs.items():
        text += f'(* keep *) wire fits_{name} = {term};\n'
        text += f'(* keep *) wire sends_{name} = {port}_valid;\n'
    return text+'endmodule\n', list(outs)


def prove(work, model, faulty=False):
    text, names = model
    work.mkdir(parents=True)
    (work/'test.sv').write_text(text)
    script = """read_verilog -sv -noautowire test.sv
hierarchy -auto-top
flatten
proc
delete -output w:*
setattr -unset init w:*
opt_clean -purge
memory_map
opt -full
check -assert
"""
    for name in names:
        script += f'sat -timeout 90 -seq 1 -set pre 1 -set sends_{name} 1 -show sends_{name}\n'
        script += f'sat -timeout 90 -seq 1 -set pre 1 -prove fits_{name} 1\n'
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys','-p',script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
    count = log.count('SAT solving finished - model found:')
    if r.returncode or count != len(names) or answers != ['FAIL' if faulty else 'SUCCESS']*len(names):
        raise ValueError((work.name, names, count, answers, log[-220:]))
    print(work.name, *names, 'rejected' if faulty else 'PASS', flush=True)


def port_guard(rtl, work, family, faulty):
    module = 'arty_top_core_udp'+('4_rx_native_core' if family=='4' else '6_rx_core')
    text, = re.findall(r'^module '+module+r'\(.*?(?=^endmodule$)', rtl, re.M | re.S)
    tie = 'native_tie0' if family == '4' else 'udp6_rx_tie1'
    if rtl.count(f".listen({tie})") != 1 or rtl.count(f"assign {tie} = 16'b0000000001111011;") != 1:
        raise ValueError(tie)
    text += """
(* keep *) wire pre = listen == 123;
wire authorized = dport == 123 || (dport >= 49152 && sport == 123);
(* keep *) wire ok = (st < 2 || st > 6 || authorized) && (!out_meta_valid ||
    out_meta_data[159:144] == 123 ||
    (out_meta_data[159:144] >= 49152 && out_meta_data[175:160] == 123));
endmodule
"""
    if faulty:
        text = once(text, "words_data[21:20] == 2'h3", "words_data[21:20] == 2'h2")
    work.mkdir(parents=True)
    (work/'test.sv').write_text(text)
    script = """read_verilog -sv -noautowire test.sv
hierarchy -auto-top
flatten
proc
delete -output w:*
opt_clean -purge
memory_map
opt -full
check -assert
sat -timeout 90 -seq 1 -set pre 1 -prove ok 1
setattr -unset init w:*
sat -timeout 90 -seq 2 -set pre 1 -set-at 1 ok 1 -prove-skip 1 -prove ok 1
"""
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys','-p',script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
    if r.returncode or answers != ['SUCCESS', 'FAIL' if faulty else 'SUCCESS']:
        raise ValueError((work.name, answers, log[-240:]))
    print(work.name, 'rejected' if faulty else 'PASS', flush=True)


def main(top, work):
    rtl = top.read_text()
    lookup = {item[0]:item for item in channels(rtl)}
    for family in '46':
        port_guard(rtl, work/('port'+family), family, False)
        port_guard(rtl, work/('fault'+family), family, True)
    for unit in UNITS:
        model = miter(rtl, unit, lookup)
        prove(work/unit, model)
        if unit == 'ipv4_tx':
            text, names = model
            text = once(text, "16'b0000100000000000", "16'b0000100000000001")
            prove(work/'ethertype', (text, names), True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
