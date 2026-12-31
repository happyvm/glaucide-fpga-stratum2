#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove a conditional, cycle-exact service bound on generated route logic."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent/'tx-admission-20261230/proof'
sys.path.insert(0, str(BASE))
from run import extract, test


def main(top, work):
    unit = extract(top).removesuffix('endmodule\n')
    original = (BASE/'route.svh').read_text()
    monitor = (HERE/'service.svh').read_text()
    for n, gap in ((1, 16382), (2, 8191), (5, 3276), (127, 128), (1, 3)):
        model = unit + original + monitor.replace('@LIMIT@', str(n)).replace('@GAP@', str(gap))
        model += '\nendmodule\n'
        assert model.count('assume (') == 4
        folder = work/f'{n}-{gap}'
        print(n, gap, n*gap+1, end=' ', flush=True)
        test(model, folder, 'prove')
    # Exact deadline, withdrawal and late completion on a small environment.
    test(model, folder, 'cover')
    for name, old, new in [
        ('early-bound', 'age <= LIMIT * GAP', 'age < LIMIT * GAP'),
        ('lost-deadline', '&& !late_finish;', ';'),
    ]:
        assert model.count(old) == 1
        test(model.replace(old, new), work/name, 'bmc', 'FAIL')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*map(Path, sys.argv[1:]))
