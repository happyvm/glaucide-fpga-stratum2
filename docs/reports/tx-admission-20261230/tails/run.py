#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the generated Ethernet frame path from the arbiter to FCS input."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import runpy
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
CREDITS = runpy.run_path(str(HERE.parent/'credits'/'run.py'))
only = CREDITS['only']
verify_wiring = CREDITS['verify_wiring']

CORE = 'arty_top_core'
ETH = CORE+'_eth_tx'
CHAN = 'arty_top_txhdl_chan'


def blocks(text):
    verify_wiring(text)
    result = {}
    for name in (CORE+'_tx_arb', ETH+'_prefix', ETH+'_bound', CHAN, CORE, ETH):
        result[name] = only(rf'^module {name}\b.*?^endmodule\n', text)
    return result


def build(block):
    # Reuse actual instance lists and channels.  Only the state taps have
    # been added to the four module interfaces. No logic is rewritten.
    parts = ['`undef FORMAL\n']
    pins = ['input clk_net, rst_net, rst, reserve, b_rx_ready', 'input [47:0] mac']
    local = []
    objects = []
    for i in range(4):
        for bus, size in [('h', 64), ('p', 38)]:
            link = f'{bus}{i}'
            pins.extend([f'input [{size-1}:0] {link}_rx_data', f'input {link}_rx_valid'])
            local.append(f'wire {link}_rx_ready;')
    local.append('wire arp_grant;')
    for link, size in [('eh', 64), ('ep', 38), ('p', 38), ('b', 38)]:
        for side in ('tx', 'rx'):
            local.append(f'wire [{size-1}:0] {link}_{side}_data;')
            local.append(f'wire {link}_{side}_valid;')
            if link != 'b' or side != 'rx':
                local.append(f'wire {link}_{side}_ready;')

    def add(parent, module, instances, taps):
        src = block[module]
        decls, assignments = [], []
        for label, width in taps:
            decls.append(f'output {width} probe_{label}')
            assignments.append(f'assign probe_{label} = {label};')
        start, rest = src.split('\n);', 1)
        parts.append(start + ',\n  ' + ',\n  '.join(decls) + '\n);' +
                     rest.removesuffix('endmodule\n') + '\n'.join(assignments) + '\nendmodule\n')
        for label, wire, size in instances:
            suffix = rf' #\(\.W\({size}\)\)' if size else ''
            raw = only(rf'^  {module}{suffix} {label}\(\n.*?^  \);', block[parent])
            if label == 'prefix':
                for port, stream in [('hdr','eh'), ('pay','ep')]:
                    for kind in ('valid','ready','data'):
                        from_wire = f'({port}_{kind})'
                        assert raw.count(from_wire) == 1
                        raw = raw.replace(from_wire, f'({stream}_rx_{kind})')
            ports = []
            for name, width in taps:
                local.append(f'wire {width.replace("W", str(size))} {wire}_{name};')
                ports.append(f'.probe_{name}({wire}_{name})')
            objects.append(raw.removesuffix('\n  );') + ',\n    ' + ', '.join(ports) + '\n  );')
    add(CORE, CORE+'_tx_arb', [('tx_arb','arb',None)], [('st',''),('pv','')])
    add(ETH, ETH+'_prefix', [('prefix','pre',None)], [('st','[1:0]'), ('count','[1:0]'),('n','[2:0]'),('error','')])
    add(ETH, ETH+'_bound', [('bound','cap',None)], [('drain',''), ('count','[15:0]')])
    # Reuse one channel module for all instances, in both enclosing modules.
    block['merged'] = block[CORE]+block[ETH]
    add('merged', CHAN, [('eh_chan','eh',64),('ep_chan','ep',38),('p_chan','p',38),('b_chan','b',38)],
        [('tail_v',''),('tail','[W-1:0]')])
    parts.extend(['module tails(\n  '+',\n  '.join(pins)+'\n);', *local, *objects,
                  (HERE/'tails.svh').read_text(), 'endmodule\n'])
    return '\n'.join(parts)


def test(root, source, task, width=None):
    root.mkdir(exist_ok=True, parents=True)
    (root/'checked.sv').write_text(source)
    config = (HERE/'check.sby').read_text()
    cfg = config.replace('@UNIT@', CHAN if width else 'tails')
    cfg = cfg.replace('@WIDTH@', f'chparam -set W {width} {CHAN}' if width else '')
    (root/'check.sby').write_text(cfg)
    out = root/('check_'+task)
    with (root/(task+'.log')).open('w') as stream:
        run = subprocess.run(['sby', '-f', '-j', '1', 'check.sby', task], cwd=root,
                             stdout=stream, stderr=subprocess.STDOUT, timeout=60)
    status = (out/'status').read_text().split()[0]
    xml = ET.parse(out/('check_'+task+'.xml'))
    assert not xml.findall(".//testcase[@type='ASSUME']")
    kind = 'cover' if task == 'cover' else 'assert'
    entries = xml.findall(f".//testcase[@type='{kind.upper()}']")
    monitor = (HERE/('queue.svh' if width else 'tails.svh')).read_text()
    assert len(entries) == len(re.findall(r'\b'+kind+r'\s*\(', monitor)) > 0
    if task == 'bmc':
        assert status == 'FAIL' and run.returncode != 0
        assert (out/'engine_0/trace.vcd').is_file()
        assert any(c.find('failure') is not None for c in entries)
        print(root.name, 'rejected', flush=True)
        return
    assert status == 'PASS' and run.returncode == 0 and not any(len(c) for c in entries)
    if task == 'cover':
        assert all((out/c.attrib['tracefile']).is_file() for c in entries)
    else:
        assert 'successful proof by k-induction' in (out/'PASS').read_text()
    print(root.name, task, 'PASS', len(entries), flush=True)


def simulation(folder, model, faulty=False):
    folder.mkdir(exist_ok=True, parents=True)
    (folder/'checked.sv').write_text(model)
    subprocess.run(['iverilog', '-g2012', '-s', 'length_test', '-o', 'sim',
                    'checked.sv', HERE/'length.sv'], check=True, cwd=folder, timeout=30)
    r = subprocess.run(['vvp', '-n', 'sim'], cwd=folder, text=True, timeout=30,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    (folder/'length.log').write_text(r.stdout)
    if faulty:
        assert r.returncode != 0 and 'output during drain' in r.stdout
        print(folder.name, 'rejected')
    else:
        assert r.returncode == 0 and 'ERROR:' not in r.stdout
        lines = [s for s in r.stdout.splitlines() if s.startswith(('frame=', 'PASS '))]
        assert len(lines) == 9 and lines[-1].startswith('PASS ')
        print(*lines, sep='\n')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--same', action='append', type=Path, default=[])
    args = parser.parse_args()
    units = blocks(args.rtl.read_text())
    base = build(units)
    for other in args.same:
        assert base == build(blocks(other.read_text())), other
    print('model', hashlib.sha256(base.encode()).hexdigest(), flush=True)
    for name in (CORE+'_tx_arb', ETH+'_prefix', ETH+'_bound', CHAN):
        print(name, hashlib.sha256(units[name].encode()).hexdigest(), flush=True)
    queue = units[CHAN].removesuffix('endmodule\n') + (HERE/'queue.svh').read_text() + 'endmodule\n'
    for task in ('prove', 'cover'):
        test(args.work/'path', base, task)
        for width in (38, 64):
            test(args.work/f'queue{width}', queue, task, width)
    simulation(args.work/'path', base)
    edits = [('lost_tail', 'assign last = (tail |', "assign last = (1'b0 |"),
             ('extra_last', '{{{data, keep}, last}', '{{{data, keep}, (last | send_h)}'),
             ('drain', 'assign out_valid = (take & (~drain));', 'assign out_valid = take;')]
    for name, old, new in edits:
        assert base.count(old) == 1
        faulty = base.replace(old, new)
        if name == 'drain':
            simulation(args.work/name, faulty, True)
        else:
            test(args.work/name, faulty, 'bmc')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
