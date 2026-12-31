#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the timing of the normal and the temporary FCS-gated model."""
import csv
from pathlib import Path
import sys


def read(folder, name, fields):
    with (folder / (name+'.csv')).open() as stream:
        rows = list(csv.DictReader(stream))
    indexed = {tuple(row[field] for field in fields): row for row in rows}
    assert rows and len(indexed) == len(rows)
    return indexed


if __name__ == '__main__':
    base, trial = map(Path, sys.argv[1:])
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('suite packets samples max_err_ns latency_changed min_delta_ns max_delta_ns poll_changed min_poll_ns max_poll_ns'.split())
    for name in ['mix', 'up', 'edge', 'shift']:
        identity = ('case', 'phase', 'request', 'token') if name == 'mix' else (
            'mode', 'phase', 'case', 'echo', 'countdown')
        original, candidate = [read(path, name, identity) for path in (base, trial)]
        assert original.keys() == candidate.keys()
        errors = [abs(float(r['t3_error_ns'])) for r in candidate.values() if r['t3_error_ns']]

        def stats(field):
            diffs = [int(candidate[k][field]) - int(original[k][field]) for k in original]
            return [sum(x != 0 for x in diffs), min(diffs), max(diffs)]

        poll = stats('poll_sfd_minus_rx_ns') if name != 'mix' else ['', '', '']
        writer.writerow([name, len(original), len(errors), max(errors), *stats('latency_ns'), *poll])
