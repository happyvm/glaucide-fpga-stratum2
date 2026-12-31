#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the generated split route and require failures for single faulty edits."""
import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
MODULE = 'arty_top_core_route'


def extract(top):
    data = top.read_text()
    unit, = re.findall(r'^module '+MODULE+r'\(.*?^endmodule\n', data, re.M | re.S)
    instance, = re.findall(r'^  '+MODULE+r' route\(\n(.*?)^  \);', data, re.M | re.S)
    ports = dict(re.findall(r'\.(\w+)\((\w+)\)', instance))
    for port in ['poll4', 'poll6', 'control4', 'control6', 'finished', 'reserve', 'clk_net', 'rst_net']:
        assert ports[port] == port
    assert ports['arp'] == 'arp_grant'
    assert data.count(f"assign {ports['track']} = 1'b1;") == 1
    for port, line in [('meta', 'rm_rx'), ('reply', 'rp_rx'), ('req4', 'q4_tx'),
                       ('req6', 'q6_tx'), ('pay4', 'y4_tx'), ('pay6', 'y6_tx')]:
        for suffix in ('data', 'ready', 'valid'):
            assert ports[f'{port}_{suffix}'] == f'{line}_{suffix}'
    return unit


def test(model, folder, task, expect='PASS'):
    folder.mkdir(parents=True, exist_ok=True)
    (folder/'checked.sv').write_text(model)
    (folder/'check.sby').write_bytes((HERE/'check.sby').read_bytes())
    with (folder/(task+'.log')).open('w') as stream:
        result = subprocess.run(['sby', '-f', '-j', '1', 'check.sby', task], cwd=folder,
                                stdout=stream, stderr=subprocess.STDOUT, timeout=90)
    out = folder/('check_'+task)
    assert (out/'status').read_text().split()[0] == expect, (folder, task)
    xml = ET.parse(out/('check_'+task+'.xml'))
    kind = 'COVER' if task == 'cover' else 'ASSERT'
    checks = xml.findall(f".//testcase[@type='{kind}']")
    if expect == 'PASS':
        assert result.returncode == 0
        assert len(checks) == len(re.findall(r'\b'+kind.lower()+r'\s*\(', model))
        assert not any(len(item) for item in checks)
        if task == 'cover':
            assert all((out/item.attrib['tracefile']).is_file() for item in checks)
        print(task, 'PASS', len(checks))
    else:
        assert result.returncode != 0 and (out/'engine_0/trace.vcd').is_file()
        failure = [item for item in checks if item.find('failure') is not None]
        assert failure, folder
        line = int(failure[0].attrib['location'].split(':')[1].split('.')[0])
        print(folder.name, 'rejected', model.splitlines()[line-1].strip())


MUTATIONS = {
    'simultaneous': ('assign take = (want & ((~track) | (empty & (~other))));',
                             'assign take = (want & empty);'),
    'nonempty': ('assign take = (want & ((~track) | (empty & (~other))));',
                 'assign take = (want & (~other));'),
    'omit_arp': ("{{7{1'b0}}, arp}", "8'b0"),
    'omit_poll6': ("{{7{1'b0}}, p6}", "8'b0"),
    'omit_control4': ("{{7{1'b0}}, control4}", "8'b0"),
    'lose_overlap': ("{{7{1'b0}}, finished}", "{{7{1'b0}}, (finished & ~other)}"),
    'short_wait': ("14'b11111111111111", "14'b11111111111110"),
    'short_hold': ("9'b101100000", "9'b101011111"),
    'no_release': ('if (((held & track) & finished))', "if (1'b0)"),
    'poll_while_waiting': ('assign reserve = (held | draining);', 'assign reserve = held;'),
}



def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--same', type=Path, action='append', default=[])
    args = parser.parse_args()
    unit = extract(args.rtl)
    assert all(unit == extract(path) for path in args.same)
    print(MODULE, hashlib.sha256(unit.encode()).hexdigest())
    monitor = (HERE/'route.svh').read_text()
    model = unit.removesuffix('endmodule\n') + monitor + 'endmodule\n'
    assert len(re.findall(r'\bassume\s*\(', model)) == 4
    for task in ('prove', 'cover'):
        test(model, args.work/'original', task)
    for name, (old, new) in MUTATIONS.items():
        assert unit.count(old) == model.count(old) == 1 and old != new, name
        test(model.replace(old, new), args.work/name, 'bmc', 'FAIL')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
