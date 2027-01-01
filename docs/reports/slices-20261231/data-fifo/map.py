#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all profiles, then map only the affected units of the compact mixed profile."""
from pathlib import Path
import subprocess
import sys
from prepare import change, module, UDP, STORE

HERE = Path(__file__).resolve().parent


def check(base, root, kind):
    for ref, trial in [('after','input'), ('plain','plain'), ('synth/rtl','synth/rtl')]:
        source = (base/ref/'arty_top.v').read_text()
        actual = (root/kind/trial/'arty_top.v').read_text()
        if change(source, kind) != actual:
            raise ValueError(f'unexpected difference in {trial}')
        if kind == 'completion' and source.replace('ram_style = "distributed"', 'ram_style = "block"') != \
                actual.replace('ram_style = "distributed"', 'ram_style = "block"'):
            raise ValueError('logic changed')
        if trial == 'synth/rtl' and (base/ref/'arty_top_board.v').read_bytes() != (root/kind/trial/'arty_top_board.v').read_bytes():
            raise ValueError('wrapper changed')
        for name in UDP if kind == 'payload' else [STORE]:
            body = module(actual, name)
            if ref == 'after':
                folder = root/name
                folder.mkdir()
                (folder/'trial.v').write_text(body+'\n')
                (folder/'gold.v').write_text(module(source, name).replace('module '+name+'(', 'module gold(')+'\n')
            elif name in UDP and body != (root/name/'trial.v').read_text().rstrip():
                raise ValueError(f'UDP differs: {name} {trial}')


if __name__ == '__main__':
    base, root = (Path(p).resolve() for p in sys.argv[1:])
    for kind in ['payload','completion']:
        check(base, root, kind)
    for name in (*UDP,STORE):
        folder = root/name
        with (folder/'map.log').open('w') as stream:
            subprocess.run(['vivado','-mode','batch','-nojournal','-nolog','-source',HERE/'map.tcl',
                            '-tclargs',name], cwd=folder, stdout=stream, stderr=subprocess.STDOUT, check=True)
        print(name, (folder/'banks.csv').read_text(), flush=True)
