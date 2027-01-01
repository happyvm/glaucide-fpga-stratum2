#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Run every Cargo test binary from a completed isolated build, including ignored tests."""
import csv
import json
import os
import re
import sys
import subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

work = Path(sys.argv[1]).resolve()
data = [json.loads(row) for row in (work/'manifest.jsonl').read_text().splitlines()]
if data[-1] != dict(reason='build-finished', success=True):
    raise ValueError('incomplete Cargo inventory')
commands = {}
for row in data:
    if (row['reason']=='compiler-artifact' and row['profile']['test'] and row['executable']
            and 'ntp_fpga' in row['package_id']):
        exe = Path(row['executable'])
        if not exe.is_relative_to(work/'build') or row['target']['name'] in commands:
            raise ValueError(exe)
        commands[row['target']['name']] = [str(exe), '--include-ignored','--test-threads=2']
commands['doctest'] = ['cargo','test','--locked','--release','-p','ntp_fpga','--doc']
gold = Path(__file__).resolve().parents[1]/'filter/rust.csv'
with gold.open() as stream:
    expected = {r['suite']:int(r['passed']) for r in csv.DictReader(stream)}
if commands.keys() != expected.keys():
    raise ValueError(commands.keys() ^ expected.keys())


def run(name):
    path = work/f'suite-{name}.log'
    with path.open('w') as stream:
        subprocess.run(commands[name], cwd=work/'project/rtl', check=True, stdout=stream,
                       stderr=subprocess.STDOUT, env=dict(os.environ,CARGO_TARGET_DIR=str(work/'build')))
    results = re.findall(r'test result: ok\. (\d+) passed; 0 failed; 0 ignored;', path.read_text())
    if results != [str(expected[name])]:
        raise ValueError((name, results))
    return name, results[0]


with ThreadPoolExecutor(4) as pool:
    rows = sorted(pool.map(run, sorted(commands, key=lambda x:x not in ('clock_disc','top_split32'))))
with (work/'rust.csv').open('w') as stream:
    out = csv.writer(stream, lineterminator='\n')
    out.writerow(['suite','passed'])
    out.writerows(rows)
print('PASS',sum(int(n) for _,n in rows),'tests')
