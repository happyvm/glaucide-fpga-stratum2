#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the clock-filter golden vectors in both original and generated filters."""
from pathlib import Path
import subprocess
import sys
import shutil

HERE = Path(__file__).resolve().parent
CORPUS = HERE.parents[3] / 'tools/golden/ntpclient/vectors/filter.txt'


def pack(words, widths):
    value = 0
    for word, width in zip(words, widths, strict=True):
        number = int(word, 0)
        if not 0 <= number < 1 << width:
            raise ValueError(word)
        value = (value << width) | number
    return value


def events():
    for line in CORPUS.read_text().splitlines():
        if not line or line.startswith('#'):
            continue
        inputs, expected = line.split(' -> ')
        kind, *fields = inputs.split()
        sample = {'sample': 1, 'miss': 0}[kind]
        widths = [2,64,64,64,64,8,2,32,32,32] if sample else [2]
        data = pack(fields, widths)
        result = pack(expected.split(), [2,1,64,64,64,64,8,8,2,32,32,32,64])
        yield f'{sample} {data:x} {result:x}\n'


if __name__ == '__main__':
    units, work = map(Path, sys.argv[1:])
    work.mkdir()
    for name in ('gold.v', 'trial.v'):
        shutil.copyfile(units/name, work/name)
    (work/'events.txt').write_text(''.join(events()))
    subprocess.run(['iverilog', '-g2012', '-s', 'compare', '-o', 'check',
                    'gold.v', 'trial.v', HERE/'compare.sv'], check=True, cwd=work)
    for mode in (0, 1):
        subprocess.run(['vvp', 'check', f'+stall={mode}'], check=True, cwd=work)
