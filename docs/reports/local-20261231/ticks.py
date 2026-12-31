#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
from pathlib import Path
import re
import sys
from events import test

HERE = Path(__file__).resolve().parent


def main(top, work):
    name = 'arty_top_core_lat'
    unit, = re.findall(r'^module '+name+r'\(.*?(?=^endmodule$)', top.read_text(), re.S | re.M)
    prefix = '`undef FORMAL\n' + unit
    model = prefix + (HERE/'ticks.svh').read_text()
    for task in ('prove', 'cover'):
        test(work/task, name, model, task, witnesses=3)
    for label, src, dst in [('first', 'sample <= phase;', 'sample <= sample;'),
                            ('second', 'stable <= sample;', 'stable <= phase;'),
                            ('xor', 'tick = (stable ^ prior)', 'tick = (sample ^ prior)')]:
        if model.count(src) != 1:
            raise ValueError(src)
        test(work/label, name, model.replace(src, dst), 'bmc', 'FAIL')

    reset = prefix + (HERE/'tick_reset.svh').read_text()
    for task in ('prove', 'cover'):
        test(work/('reset_'+task), name, reset, task, witnesses=3)
    for label, src, dst in [('phase', 'phase <= 0;', 'phase <= phase;'),
                            ('prior', 'prior <= 0;', 'prior <= prior;'),
                            ('remaining', 'remaining <= 0;', 'remaining <= remaining;')]:
        if reset.count(src) != 1:
            raise ValueError(src)
        test(work/label, name, reset.replace(src, dst), 'bmc', 'FAIL')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
