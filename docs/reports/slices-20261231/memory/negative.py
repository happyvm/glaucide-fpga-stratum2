#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the value comparison alone detects a lost tail and stale idle data."""
from pathlib import Path
import re
import subprocess
import sys

CHANGES = {
    'distributed': [('front ^ head_v', 'front'), ('{~head_v,front}', "{1'b0,front}")],
    'block': [('mem[{1\'b0,back}]', "mem[{1'b0,front}]"), ('wire clear = rst || !next_valid', 'wire clear = rst')],
}


def check(root, kind, label, old, new):
    source = root/kind/'proof/u6m'
    target = root/kind/'negative'/label
    target.mkdir(parents=True)
    text = (source/'fifo.v').read_text()
    if text.count(old) != 1:
        raise ValueError(old)
    (target/'fifo.v').write_text(text.replace(old,new))
    test = (source/'test.sv').read_text().split('    always @*')[0]
    (target/'test.sv').write_text(test + '    always @* assert(a == b);\nendmodule\n')
    body = (source/'equiv.sby').read_text().split('[engines]')[1]
    (target/'bad.sby').write_text('[options]\nmode bmc\ndepth 6\n[engines]'+body)
    log = target/'bad.log'
    with log.open('w') as stream:
        r = subprocess.run(['sby','bad.sby'], cwd=target, stdout=stream, stderr=subprocess.STDOUT,
                           timeout=90)
    result = log.read_text()
    if r.returncode != 2 or 'DONE (FAIL, rc=2)' not in result:
        raise ValueError(log)
    step, = re.findall(r'summary: +failed assertion test\..* step (\d+)', result)
    print(f'{kind},{label},rejected,{step}')


if __name__ == '__main__':
    print('variant,fault,result,step')
    if sys.argv[2:] == ['banks']:
        for label, old, new in [
            ('tail', 'front ^ head_v', 'front'),
            ('idle', 'assign rx_data = head_v ?', "assign rx_data = 1'b1 ?"),
            ('pop', 'front ^ pop', 'front'),
            ('full', 'tx_valid & ~tail_v;', 'tx_valid;'),
        ]:
            check(Path(sys.argv[1]), 'banks', label, old, new)
        sys.exit(0)
    for kind, changes in CHANGES.items():
        for label, change in zip(['tail','idle'], changes, strict=True):
            check(Path(sys.argv[1]), kind, label, *change)
