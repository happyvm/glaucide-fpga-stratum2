#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check if an old delay contributes to suppression of a later accurate reply."""
import csv
from pathlib import Path
import sys
import lag
from lag import repeated


def main():
    top, work = [Path(arg).resolve() for arg in sys.argv[1:]]
    paths = dict(v7=top, lag=lag.variant(top, work/'lag'))
    repeated.CASES['separate'] = ([1, 4], [1, 5, 9], 10)
    repeated.CASES['last_only'] = ([4], [1, 5, 9], 10)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns,case,index,hold_ns,freeze_word_ns,v7_error_ns,lag_status,lag_error_ns,lag_prefix_nibbles'.split(','))
    for phase in (8, 21):
        for name, path in paths.items():
            repeated.build(path, work/name/str(phase), phase)
        for case in ('last_only', 'separate'):
            series = {}
            for name in paths:
                lines = repeated.simulate(work/name/str(phase), case)
                series[name] = list(repeated.inspect(lines, case, phase))
            for a, b in zip(series['v7'], series['lag'], strict=True):
                assert a['status'] == 'ok'
                assert a['index'] == b['index'] and a['internal_sfd_ns'] == b['internal_sfd_ns']
                assert a['t3_out_ns'] == b['t3_out_ns']
                if a['t3_pin_ns'] is not None:
                    assert abs(a['t3_pin_ns']) <= 100
                if b['status'] == 'ok':
                    assert a['t3_pin_ns'] == b['t3_pin_ns']
                if a['index'] in (1, 4) or b['status'] == 'drop':
                    writer.writerow([phase, case, a['index'], a['first_stop_ns'], a['t3_out_ns'],
                                     a['t3_pin_ns'], b['status'], b['t3_pin_ns'], b['visible_nibbles']])
            sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
