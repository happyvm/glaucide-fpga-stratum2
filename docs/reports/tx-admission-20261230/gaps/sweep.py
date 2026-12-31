#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Measure short interruptions on temporary copies of the generated split top."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'repeated'))
import repeated


def variant(top, work, samples):
    source = top.read_text()
    old = "assign gap = ((watch & (~tick)) & (quiet == 3'h7));"
    assert source.count(old) == 1
    work.mkdir(parents=True, exist_ok=True)
    path = work / 'arty_top.v'
    assert path.resolve() != top.resolve()
    path.write_text(source.replace(old, old.replace("3'h7", f"3'h{samples - 1}")))
    return path


def main():
    top, work = [Path(arg).resolve() for arg in sys.argv[1:]]
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('samples,phase_ns,case,extra_ns,pauses,start_gap_ns,gaps,target_drop,other_drop,max_visible,errors_over_100,max_abs_ns,recovery_ns'.split(','))
    for samples in (8, 7, 6, 5):
        path = variant(top, work / str(samples), samples)
        for phase in (8, 21):
            folder = path.parent / str(phase)
            repeated.build(path, folder, phase)
            for case in ('control', 'short', 'short30', 'short20', 'dense20', 'dense10'):
                lines = repeated.simulate(folder, case)
                # Classify any startup alarm before the initial ARP commit
                # separately. Retain all other events, including quarantine.
                startup = [line for line in lines if line.startswith('X02 GAP ')
                           and int(line.split()[2]) < 1000]
                assert len(startup) <= 1
                if startup:
                    assert samples <= 6
                    assert int(startup[0].split()[2]) < next(
                        int(x.split()[2]) for x in lines if x.startswith('X02 COMMIT '))
                lines = [line for line in lines if line not in startup]
                rows = list(repeated.inspect(lines, case, phase))
                targets, steps, duration = repeated.CASES[case]
                dropped = [r for r in rows if r['status'] == 'drop']
                direct = [r for r in dropped if r['index'] in targets]
                errors = [abs(r['t3_pin_ns']) for r in rows if r['t3_pin_ns'] is not None]
                assert len(rows) == 22 and len(errors) >= 2
                assert all(r['status'] == 'ok' for r in rows[-2:])
                gaps = sum(line.startswith('X02 GAP ') for line in lines)
                if targets:
                    assert len(direct) == (2 if 40 + duration > samples*10 else 0)
                else:
                    assert not gaps and not dropped
                writer.writerow([samples, phase, case, duration, len(steps),
                                 startup[0].split()[2] if startup else None, gaps,
                                 len(direct), len(dropped)-len(direct),
                                 max((r['visible_nibbles'] for r in dropped), default=0),
                                 sum(e > 100 for e in errors), max(errors), max(errors[-2:])])
                sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
