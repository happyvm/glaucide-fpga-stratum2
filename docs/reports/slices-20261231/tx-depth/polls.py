#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the upstream offers missing from the passive MII scenarios."""
import csv
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tx-admission-20261230/polls"))
import run


def replay(job):
    source, work, case = job
    run.build(work/case.profile, source.read_text(), case)
    run.simulate(work, case)
    return (work/case.name/'trace.log').read_bytes()


if __name__ == '__main__':
    gold, trial, work = map(Path, sys.argv[1:])
    cases = {case.profile: case for case in run.cases() if case.scenario != 'follow'}
    specs = [(source, work/label, case) for case in cases.values()
             for label, source in [('gold', gold), ('trial', trial)]]
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(replay, specs))
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['case','offers','grants','confirmations'])
    for i in range(0,len(results),2):
        trace = results[i]
        counts = [trace.count(b'COL '+token+b' ') for token in (b'OFFER',b'POLL',b'CONFIRM')]
        if trace != results[i+1] or not min(counts):
            raise ValueError((specs[i][2], counts))
        out.writerow([specs[i][2].name, *counts])
