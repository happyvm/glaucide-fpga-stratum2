#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Flip one observed bit at a time on response 2 of each blocked sequence."""
from pathlib import Path
import sys

from mode import inspect, simulate


def check(folder):
    failures = 0
    for family in (4, 6):
        for key in (0, 1):
            seed = simulate(folder, family, key, 'seed', 0, [], True)
            t2 = [0]+[r[5] for r in seed['DEC']]
            for plan in ('main', 'old'):
                ev = simulate(folder, family, key, plan, 1, [], True)
                inspect(ev, family, key, plan, 1, t2)
                reg_idx = next(i for i, row in enumerate(ev['REG']) if row[0] == ev['T3'][1][0]+10)
                # The boot frame precedes the four NTP responses. Flip the
                # final word's marker (data[0] = packed bit 6) or its decode.
                for stage, index, field, bit in (
                    ('REG', reg_idx, 1, 0), ('FCS', 2, 4, 6), ('CROSS', 2, 2, 6),
                    ('STORE', 2, 2, 0), ('HEAD', 2, 2, 64), ('HEAD', 2, 7, 0)
                ):
                    original = ev[stage][index]
                    bad = list(original)
                    bad[field] ^= 1 << bit
                    ev[stage][index] = tuple(bad)
                    try:
                        inspect(ev, family, key, plan, 1, t2)
                    except AssertionError:
                        failures += 1
                    else:
                        raise AssertionError(('undetected', family, key, plan, stage, field))
                    finally:
                        ev[stage][index] = original
    assert failures == 48
    print(f'{failures} altered traces rejected')


if __name__ == '__main__':
    check(Path(sys.argv[1]))
