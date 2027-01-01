#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run the generated RTL in lockstep against the independent project vectors."""
from pathlib import Path
import subprocess as sp
import sys
from equivalence import SHARING, separate, require

HERE = Path(__file__).resolve().parent
VECTORS = HERE.parents[3] / 'tools/golden/ntpclient/vectors/selection.txt'


def pack(values, widths):
    # The leading epoch is zero for this historical corpus.
    bits = 0
    for value, width in zip(values, widths, strict=True):
        n = int(value, 16)
        require(n < 1 << width, value)
        bits = (bits << width) | n
    return bits


def events():
    pending = None
    for line in VECTORS.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        tag, *v = line.split()
        if tag == 'scenario':
            require(pending is None, line)
            new, sources = 1, int(v[1])
        elif tag == 'stat':
            require(pending is None, line)
            when = v[0]
            pending = pack(v[1:], [2,1,64,64,64,64,8,8,2,32,32,32,64])
        else:
            require(tag == 'sel' and pending is not None, line)
            expected = pack(v, [1,2,64,64,64,8,2,32,32,32,64,64,64])
            yield f'{new} {sources} {when} {pending:x} {expected:x}\n'
            new, pending = 0, None
    require(pending is None, 'incomplete vector')


if __name__ == '__main__':
    old, new, work = map(Path, sys.argv[1:4])
    kind, = sys.argv[4:] or ['cluster']
    require(kind in SHARING or kind == 'jitter', kind)
    work.mkdir()
    for path, name in [(old, 'gold'), (new, 'trial')]:
        (work / f'{name}.v').write_text('module ' + name + separate(path)[1])
    (work / 'events.txt').write_text(''.join(events()))
    sp.run(['iverilog', '-g2012', '-D'+kind.upper(), '-s', 'compare', '-o', 'check', 'gold.v', 'trial.v',
            HERE/'compare.sv'], check=True, cwd=work)
    for mode in [0, 1]:
        sp.run(['vvp', 'check', f'+stall={mode}'], check=True, cwd=work)
