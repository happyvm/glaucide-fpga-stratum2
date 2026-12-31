#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Perturb recorded events without touching the RTL or saved logs."""
from pathlib import Path
import sys
import probe


def change(lines, prefix, index, field, bit):
    copy = lines.copy()
    row = [i for i, line in enumerate(copy) if line.startswith(prefix)][index]
    data = copy[row].split()
    data[field] = f'{int(data[field], 16) ^ (1 << bit):x}'
    copy[row] = ' '.join(data)
    return copy


def main(work):
    count = 0
    for phase in (8, 21):
        for lines, ref, at, sign in probe.cases(None, work/str(phase), phase, True):
            if not sign:
                continue
            probe.inspect(lines, ref, at, sign)
            for args in (
                ('X02 HEAD ', 1, 7, 0),  # reject at sfd_e
                ('X02 CAP ', 1, 5, 32),  # one second added to the capture
                ('X02 ROW ', 1, 5, 0),   # confirmation RAM at second decision
                ('BAR ', 1, 2, 0),       # epoch barrier disabled
            ):
                try:
                    probe.inspect(change(lines, *args), ref, at, sign)
                except AssertionError:
                    count += 1
                else:
                    raise AssertionError(('undetected', phase, at, sign, args))
    assert count == 96
    print(f'{count} altered traces rejected')


if __name__ == '__main__':
    main(Path(sys.argv[1]))
