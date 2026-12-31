#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Require specific incorrect observations from mutated temporary RTL copies."""
from pathlib import Path
import argparse
import re
import subprocess
import tempfile

import replay


def change(source, work, prefix, edit):
    module = 'client' if prefix == 'miss_data' else 'sync_engine_filter'
    body, = re.findall(r'^module arty_top_core_' + module + r'\(.*?^endmodule', source, re.M | re.S)
    line, = re.findall('^  assign ' + prefix + r' = [^;]*;', body, re.M)
    assert source.count(line) == 1
    replacement = edit(line)
    if replacement == line:
        raise ValueError(f'no change at {line}')
    copy = work / 'altered.v'
    copy.write_text(source.replace(line, replacement))
    return copy


def producer(source, work, replacement, kind, hold, mismatch):
    copy = change(source, work, 'miss_data', lambda line: line.replace('miss_epoch', replacement))
    subprocess.run(['iverilog', '-g2012', '-s', 'producer', '-o', 'sim',
                    copy, replay.HERE / 'producer.sv'], check=True, cwd=work)
    proc = subprocess.run(['vvp', 'sim', f'+kind={kind}', '+peer=1', f'+hold={hold}'],
                          cwd=work, text=True, timeout=5, stdout=subprocess.PIPE,
                          stderr=subprocess.STDOUT)
    if proc.returncode != 1 or 'tag changed ' + mismatch not in proc.stdout:
        raise RuntimeError(proc.stdout)
    print(replacement, 'detected', mismatch)


def consumer(source, work, name, edit, case, extra):
    copy = change(source, work, 'take_m', edit)
    width = replay.build(copy, work)
    assert width in (18, 19)
    cases = [item for item in replay.CASES if item[0] == case]
    trial, = cases
    try:
        replay.run(work, width, trial, 1, 0)
    except replay.StatMismatch as failure:
        if failure.actual != extra(failure.expected):
            raise
        print(name, 'detected', case)
    else:
        raise RuntimeError(f'{name} survived')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    source = parser.parse_args().rtl.read_text()
    with tempfile.TemporaryDirectory() as name:
        work = Path(name)
        producer(source, work, 'epoch', 2, 21, '4102 != 4100')
        producer(source, work, 'request_epoch_w', 6, 0, '4100 != 4102')
        consumer(source, work, 'parity', lambda line: line.replace(
            'miss_data[17:2] == epoch', 'miss_data[2] == epoch[0]'),
            'two', lambda stats: stats + [stats[-1]])
        consumer(source, work, 'future', lambda line: line.replace(
            'miss_data[17:2] == epoch', 'miss_data[17:2] >= epoch'),
            'future', lambda stats: stats[:1] + [(1, 1, 0, 0, 0)] + stats[1:])
        consumer(source, work, 'exhaustion', lambda line: line.replace(
            '(~epoch[15])', "1'b1"), 'exhausted', lambda stats: stats + [stats[-1]] * 9)


if __name__ == '__main__':
    main()
