#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Collect the proof and primitive-model results, rejecting partial runs."""
import csv
from pathlib import Path
import sys
from prepare import WIDTHS


def collect(work, variants=('distributed','block')):
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('variant,profile,codecs,ipv6_prefix,queues,producers,receive,negative'.split(','))
    for variant in variants:
        root = work/variant
        for profile in ('plain','input','rtl'):
            d = root/'metadata'/profile
            if (d/'codec.log').read_text().strip() != ('PASS: 32 exact metadata codecs and '
                    'IPv6 prefix admission, valid and idle outputs'):
                raise ValueError(d)
            counts = []
            rejected = 0
            for name, count, faults in [('channels',33,7),('producers',15,3),('receive',4,3)]:
                lines = (d/(name+'.log')).read_text().splitlines()
                if (len(set(lines)) != count+faults or len(lines) != count+faults or
                        sum(line.endswith(' PASS') for line in lines) != count or
                        sum(line.endswith(' rejected') for line in lines) != faults):
                    raise ValueError((variant,profile,name))
                counts.append(count)
                rejected += faults
            out.writerow([variant,profile,32,'PASS',*counts,rejected])
        for width in WIDTHS.values():
            path = root/'mapped'/str(width)
            sim = (path/'sim.log').read_text().splitlines()
            if sim[0] != f'PASS {width} 8192 24' or len(sim) != 2 or '$finish' not in sim[1]:
                raise ValueError(path)


if __name__ == '__main__':
    collect(Path(sys.argv[1]), sys.argv[2:] or ('distributed','block'))
