#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Inventory the actual SBY verdicts, including failures, for the current generator."""
import csv
from pathlib import Path
import re
import sys


def inventory(work):
    rows = {}

    def sby(folder, unit):
        cfg = (folder / unit / (unit + '.sby')).read_text()
        mode, = re.findall(r'^mode (\w+)$', cfg, re.M)
        depth, = re.findall(r'^depth (\d+)$', cfg, re.M)
        if 'abc pdr' in cfg:
            mode, depth = 'pdr', ''
        log = (folder / unit / unit / 'logfile.txt').read_text()
        (status, rc), = re.findall(r'DONE \((\w+), rc=(\d+)\)', log)
        if (status, rc) not in [('PASS', '0'), ('FAIL', '2')] or not (folder / unit / unit / status).exists():
            raise ValueError(f'Incomplete verdict for {unit}')
        return mode, depth, status

    for batch, folder in [('induction', 'induction'), ('transport', 'transport/prove'),
                          ('server', 'server/proof'), ('extra', 'extra-units')]:
        root = work / folder
        for task in sorted(root.glob('*/*.sby')):
            name = task.stem
            if name in rows or name != task.parent.name:
                raise ValueError(task)
            cover = ''
            coverage = (work / 'transport' if batch == 'transport' else root) / 'cover'
            if (coverage / name).is_dir():
                mode, cover, verdict = sby(coverage, name)
                if (mode, verdict) != ('cover', 'PASS'):
                    raise ValueError(f'Cover failed for {name}')
            rows[name] = (batch, *sby(root, name), cover)
    crc = (work / 'extra-units/crc_word32.log').read_text()
    if crc.count('PASS') != 7 or crc.count('PASS negative control') != 2 or 'FAIL' in crc:
        raise ValueError('CRC symbolic and SAT checks')
    rows['crc_word32'] = ('crc-word32', 'sat', '', 'PASS', '')
    generator = Path(__file__).resolve().parents[6] / 'rtl/src/bin/formal_gen.rs'
    selectors = set(re.findall(r'Some\("(\w+)"\)', generator.read_text()))
    if selectors != rows.keys():
        raise ValueError(f'Generator vs. results: {selectors ^ rows.keys()}')
    return rows


if __name__ == '__main__':
    records = inventory(Path(sys.argv[1]))
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('selector batch mode depth status cover_pass_depth'.split())
    for name in sorted(records):
        writer.writerow((name, *records[name]))
    sys.exit(1 if any(row[3] != 'PASS' for row in records.values()) else 0)
