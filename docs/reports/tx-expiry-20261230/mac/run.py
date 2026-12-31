#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove pin suppression against the same MAC unmuted or the previous split MAC."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import xml.etree.ElementTree as ET

HERE = Path(__file__).resolve().parent
OLD_SHA = '8c0b7dfc5af109c4e41808e4449afaefaa382c0b33752451d819b6b6d51834a4'


def extract(path):
    mac, = re.findall(r'^module arty_top_mii_tx\(.*?^endmodule\n', path.read_text(), re.M | re.S)
    if re.search(r'\b(assume|restrict)\s*\(', mac):
        raise ValueError('unexpected environmental constraint')
    return mac


def observe(mac, dut):
    # Expose only passive probes in the extracted module. For the previous
    # split MAC the unused input keeps the two test interfaces identical.
    name = 'mac_dut' if dut else 'mac_clean'
    ports = '  output f_mark, output [31:0] f_control,\n'
    values = ('  assign f_mark = o_sfd;\n'
              '  assign f_control = {state,cnt,len,byte_rw,last,err,start,ended,abort};\n')
    if dut:
        ports += '  output f_muted,\n'
        values += '  assign f_muted = muted;\n'
    if 'input mute,' not in mac:
        if dut or sha256(mac.encode()).hexdigest() != OLD_SHA:
            raise ValueError('expected mute input or the v4 reference')
        ports += '  input mute,\n'
    prefix = 'module arty_top_mii_tx(\n'
    if not mac.startswith(prefix):
        raise ValueError('MAC header changed')
    return 'module ' + name + '(\n' + ports + mac[len(prefix):-len('endmodule\n')] + values + 'endmodule\n'


def execute(folder, task):
    log = folder / (task + '.log')
    with log.open('w') as stream:
        result = subprocess.run(['sby', '-f', '-j', '1', 'mute.sby', task], cwd=folder,
                                stdout=stream, stderr=subprocess.STDOUT, timeout=180)
    work = folder / ('mute_' + task)
    status = 'FAIL' if task == 'bad' else 'PASS'
    if result.returncode != (2 if task == 'bad' else 0) or not (work / status).is_file():
        raise RuntimeError(f'{log}\n{log.read_text()[-1600:]}')
    return work


def check(folder, task):
    kind = 'assert' if task == 'prove' else 'cover'
    source = (folder/'dut.sv').read_text() + (folder/'compare.sv').read_text()
    count = len(re.findall(rf'\b{kind}\s*\(', source))
    work = execute(folder, task)
    il = (work/'model/design.il').read_text()
    if 'parameter \\FLAVOR "assume"' in il:
        raise ValueError('unexpected assumption in RTLIL')
    if not count or il.count(f'parameter \\FLAVOR "{kind}"') != count:
        raise ValueError(f'not all {count} {kind} properties reached RTLIL')
    if task == 'prove':
        with (work/'model/design_aiger.aig').open('rb') as stream:
            header = stream.readline().split()
        if header[0] != b'aig' or int(header[6]) != count:
            raise ValueError(f'expected {count} assertions in AIGER, got {header}')
    else:
        tree = ET.parse(work/'mute_cover.xml')
        cases = tree.findall(".//testcase[@type='COVER']")
        if len(cases) != count or any(len(case) for case in cases):
            raise ValueError(f'expected {count} witnesses')
        for case in cases:
            if not (work/case.attrib['tracefile']).is_file():
                raise ValueError('missing cover trace')
    print(f'PASS {kind} {count}', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--same', action='append', type=Path, default=[])
    parser.add_argument('--baseline', type=Path, help='optional independent v4 split reference')
    args = parser.parse_args()
    mac = extract(args.rtl)
    for path in args.same:
        if extract(path) != mac:
            raise ValueError(f'MAC differs in {path}')
    clean = extract(args.baseline) if args.baseline else mac
    if args.baseline and sha256(clean.encode()).hexdigest() != OLD_SHA:
        raise ValueError('expected the v4 split MAC')
    folder = args.work
    folder.mkdir(exist_ok=True, parents=True)
    for name in ('mute.sby', 'compare.sv', 'witness.sv'):
        (folder/name).write_bytes((HERE/name).read_bytes())
    for name, source in [('dut', mac), ('clean', clean)]:
        print(name, sha256(source.encode()).hexdigest(), flush=True)
        (folder/(name+'.sv')).write_text(observe(source, name == 'dut'))
    for task in ('prove', 'cover'):
        check(folder, task)


if __name__ == '__main__':
    main()
