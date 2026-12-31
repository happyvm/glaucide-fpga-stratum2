#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative checks on saved traces only. A passing baseline is mandatory."""
import argparse
import csv
from pathlib import Path
import sys
import check


def changed(lines, i, replacement):
    assert lines[i] != replacement
    return lines[:i] + [replacement] + lines[i+1:]


def variants(lines):
    def first(label):
        return next(i for i, line in enumerate(lines) if line.startswith(label+' '))

    i = next(i for i, line in enumerate(lines) if line.startswith('EV ') and line.endswith(' tx_sfd'))
    yield 'wrong_phase', changed(lines, i, f'EV {int(lines[i].split()[1])+1} tx_sfd')
    i = first('STAMP')
    yield 'stamp_missing', lines[:i] + lines[i+1:]
    yield 'stamp_offset', changed(lines, i, f'STAMP {int(lines[i].split()[1], 16)+8:x}')
    i = first('WORD')
    yield 'word_corrupt', changed(lines, i, f'WORD {int(lines[i].split()[1], 16)^64:x}')
    i = next(i for i, line in enumerate(lines) if line.startswith('WORD ') and int(line.split()[1],16)&2)
    yield 'err_inverted', changed(lines, i, f'WORD {int(lines[i].split()[1], 16)^1:x}')
    i = first('COUNT')
    for field in (1, 2, 3, 4, 5, 6, 7, 8):
        cols = lines[i].split()
        cols[field] = str(int(cols[field])+1)
        yield f'counter_{field}', changed(lines, i, ' '.join(cols))
    i = first('IDLE')
    for field in range(1, 8):
        cols = lines[i].split()
        cols[field] = 'f' if field == 1 else '1'
        yield f'busy_{field}', changed(lines, i, ' '.join(cols))
    # Remove the last response or change one of its FCS symbols.
    pins = [(i, line.split()) for i, line in enumerate(lines) if line.startswith('TX ')]
    i, cols = pins[-1]
    cols[2] = f'{int(cols[2],16)^1:x}'
    yield 'bad_fcs', changed(lines, i, ' '.join(cols))
    selected = [i for i, _ in pins[-1:]]
    for (j, token), (_, after) in zip(reversed(pins[:-1]), reversed(pins[1:]), strict=True):
        if int(token[1])+1 != int(after[1]):
            break
        selected.append(j)
    indices = set(selected)
    yield 'loss', [line for j, line in enumerate(lines) if j not in indices]
    # Modify a byte in an otherwise valid response, then repair its FCS.
    indices = sorted(indices)
    nibbles = [int(lines[j].split()[2], 16) for j in indices]
    wire = bytes(a + (b << 4) for a,b in zip(nibbles[::2], nibbles[1::2], strict=True))
    data = check.flip(wire[len(check.PREAMBLE):-4], 0, 0)
    replacement = check.PREAMBLE + data + check.fcs(data)
    updated = lines.copy()
    for pos, j in enumerate(indices):
        nibble = (replacement[pos // 2] >> ((pos%2)*4)) & 15
        updated[j] = f'TX {lines[j].split()[1]} {nibble:x}'
    assert len(list(check.frames(updated))) == len(list(check.frames(lines)))
    yield 'wrong_mac_with_valid_fcs', updated
    if any(line.startswith('SERVE ') for line in lines):
        i = first('SERVE')
        yield 'duplicate_admission', lines[:i] + [lines[i]] + lines[i:]


def main(work, phase):
    if not __debug__:
        raise SystemExit('Python assertions required')
    rows = csv.writer(sys.stdout, lineterminator='\n')
    rows.writerow(('case', 'controls', 'detected'))
    for case in check.CASES:
        requests = check.plan(case)
        lines = (work/case/'run.log').read_text().splitlines()
        check.verify(lines, requests, phase)
        seen = set()
        for name, trial in variants(lines):
            assert name not in seen
            try:
                check.verify(trial, requests, phase)
            except AssertionError:
                seen.add(name)
            else:
                raise RuntimeError(f'{case} missed {name}')
        expected = 24 if case.split('_')[-1] in check.TYPES[:4] else 23
        assert len(seen) == expected
        rows.writerow([case, expected, len(seen)])


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phase', type=int, default=8, choices=range(40))
    args = parser.parse_args()
    main(args.work, args.phase)
