#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Account for each observed exchange after mix/traffic.py has verified the pin traces."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import sys


def main(frames):
    with frames.open() as stream:
        rows = list(csv.DictReader(stream))
    groups = defaultdict(list)
    for row in rows:
        kind = row['kind'].split('-')[0]
        groups[kind].append(row)
    if len(rows) != 368 or set(groups) != {'a','ns','e4','e6','n4','n6','s4','s6'}:
        raise ValueError('incomplete traffic matrix')
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('kind frames normal leak RATE rx_wire_bytes tx_wire_bytes max_ratio max_rx_grant_ns max_grant_commit_ns max_commit_sfd_ns max_total_ns'.split())
    for kind, samples in sorted(groups.items()):
        results = Counter()
        rx = tx = 0
        ratios, delays = [], []
        for r in samples:
            results[r['result']] += 1
            received, sent = (int(r[k]) for k in ('rx_bytes', 'tx_bytes'))
            if kind in ('n4','s4','n6','s6'):
                expected = 94 + 20*(kind[1] == '6') + 20*(kind[0] == 's')
                if (received, sent) != (expected, expected) or r['result'] not in ('normal','leak','RATE'):
                    raise ValueError(r)
            elif r['result'] != 'reply':
                raise ValueError(r)
            # FCS included in frames.csv. Add preamble/SFD and nominal minimum IFG.
            rx += received + 20
            tx += sent + 20
            ratios.append((sent + 20)/(received + 20))
            a, b, c, d = (int(r[k]) for k in ('rx_sfd_ns','grant_ns','commit_ns','tx_sfd_ns'))
            if not a < b < c < d or d-a != int(r['latency_ns']):
                raise ValueError(r)
            delays.append((b-a, c-b, d-c, d-a))
        out.writerow([kind, len(samples), results['normal'], results['leak'], results['RATE'],
                      rx, tx, f'{max(ratios):.6f}', *map(max, zip(*delays))])


if __name__ == '__main__':
    main(Path(sys.argv[1]))
