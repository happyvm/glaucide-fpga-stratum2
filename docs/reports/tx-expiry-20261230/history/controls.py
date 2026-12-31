#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the replay rejects false confirmations and stale historical use."""
from pathlib import Path
import sys
import history


def changed(lines, event, index, field, value):
    out = lines.copy()
    row = [k for k, s in enumerate(lines) if s.startswith('X02 '+event+' ')][index]
    data = out[row].split()
    if int(data[field], 16) == value:
        raise ValueError('control did not change the trace')
    data[field] = f'{value:x}'
    out[row] = ' '.join(data)
    return out


def main(folder):
    rejected = 0
    for family in (4, 6):
        seed = (folder/f'{family}-seed-1-0-0.log').read_text().splitlines()
        t2 = [0]+[r[5] for r in history.score._events(seed)['DEC']]
        for target in (1, 2):
            for position in (0, 21):
                args = (family, 'chain', target, position, history.HOLD, t2)
                lines = history.simulate(folder, *args, recheck=True)
                history.inspect(lines, *args)
                ev = history.score._events(lines)
                stamp = ev['CAP'][target][-1]
                context = ev['ROW'][target][1]
                for mutation in (
                    changed(lines, 'ROW', target, 5, (t2[target] << 64) | stamp),
                    changed(lines, 'ROW', target, 6, context),
                    changed(lines, 'T3', target, 5, 2),
                    changed(lines, 'T3', target+1, 4, stamp),
                ):
                    try:
                        history.inspect(mutation, *args)
                    except AssertionError:
                        rejected += 1
                    else:
                        raise ValueError('corrupted history accepted')
    print(f'{rejected} invalid traces rejected')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
