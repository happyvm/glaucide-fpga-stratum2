#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the elaborated dual-clock store for all profiles before technology mapping."""
from pathlib import Path
import csv
import hashlib
import subprocess
import sys
from prepare import STORE, module, completion

DEBUG = Path(__file__).resolve().parents[4]/'rtl/hdl/arty_debug_sfd.v'


def elaborate(folder, design, sfd):
    folder.mkdir(parents=True)
    (folder/'store.v').write_text(design+'\n'+(DEBUG.read_text() if sfd else ''))
    script = (f'read_verilog -noautowire store.v; hierarchy -check -top {STORE}; '
              'proc; opt_clean; memory_collect; check -assert; write_rtlil -sort model.il')
    with (folder/'synth.log').open('w') as stream:
        subprocess.run(['yosys','-p',script],cwd=folder,stdout=stream,
                       stderr=subprocess.STDOUT,check=True)
    return (folder/'model.il').read_text().splitlines()


def check(base, root):
    writer = csv.writer(sys.stdout,lineterminator='\n')
    writer.writerow(['profile','different_attributes','common_rtlil_sha256'])
    for original,trial in [('plain','plain'),('after','input'),('synth/rtl','synth/rtl')]:
        folder = root/'transition'/trial
        a = module((base/original/'arty_top.v').read_text(), STORE)
        b = module((root/'completion'/trial/'arty_top.v').read_text(), STORE)
        if completion(a) != b:
            raise ValueError('unexpected source delta')
        lhs = elaborate(folder/'gold', a, trial=='synth/rtl')
        rhs = elaborate(folder/'trial', b, trial=='synth/rtl')
        changes = 0
        for line, other in zip(lhs,rhs,strict=True):
            if line == other:
                continue
            if (line.strip(),other.strip()) != (r'attribute \ram_style "distributed"',
                                               r'attribute \ram_style "block"'):
                raise ValueError(f'unexpected RTLIL difference: {line[:100]} / {other[:100]}')
            changes += 1
        if changes!=3:
            raise ValueError(changes)
        common = '\n'.join(x for x in lhs if not x.strip().startswith(r'attribute \ram_style '))
        writer.writerow([trial,changes,hashlib.sha256(common.encode()).hexdigest()])


if __name__ == '__main__':
    check(*map(Path,sys.argv[1:]))
