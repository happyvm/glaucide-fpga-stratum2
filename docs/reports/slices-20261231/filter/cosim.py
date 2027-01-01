#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Summarize the clock filter's strict co-simulation logs."""
import csv
from pathlib import Path
import re
import sys


def report(results):
    with results.open() as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != 38 or len({r['test'] for r in rows}) != 38:
        raise ValueError('incomplete filter suite')
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['test','result','benches','streaming_vectors'])
    for row in sorted(rows, key=lambda r:r['test']):
        name = row['test']
        folder = results.parent/'clock_filter'/name.replace(':','_')
        logs = list(folder.glob('bench-*/replay.log'))
        status = 'COMPILE_ONLY' if name == 'lowers_to_verilog' else 'PASS'
        if row['result'] != status or row['details'] != status or len(logs) != int(row['benches']):
            raise ValueError(name)
        vectors = 0
        for log in logs:
            if 'the lowering agrees with the trace' not in log.read_text():
                raise ValueError(log)
            msg = (log.parent/'generator.log').read_text()
            match = re.search(r'(\d+) streaming vectors',msg)
            if not match:
                raise ValueError(log, msg[:80])
            vectors += int(match[1])
        writer.writerow([name, status, len(logs), vectors])


if __name__ == '__main__':
    report(Path(sys.argv[1]))
