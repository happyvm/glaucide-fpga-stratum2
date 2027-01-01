#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Require real counterexamples for four deliberately faulty selectors."""
from pathlib import Path
import subprocess as sp
import sys

CHECK = Path(__file__).resolve().parents[1] / 'equivalence.py'
MUTATIONS = {
    'rem': [
        ('shifted_divider', 'assign dr = sr[33:0];', 'assign dr = sr[34:1];'),
        ('stale_root', "sr <= 39'b" + '0'*39 + ';', 'sr <= sr;'),
    ],
    'square': [
        ('shifted_square', 'assign sq = maxs[67:0];', 'assign sq = maxs[68:1];'),
        ('stale_maximum', 'maxs <= acc_n;', 'maxs <= maxs;'),
    ],
}


def main():
    before, after, out = map(Path, sys.argv[1:4])
    kind = sys.argv[4]
    out.mkdir()
    marker = 'module arty_top_core_sync_engine_selection('
    start, body = after.read_text().split(marker)
    logic, end = body.split('endmodule', 1)
    for name, old, new in MUTATIONS[kind]:
        if logic.count(old) != 1:
            raise ValueError(f'{name}: unexpected RTL')
        mutated = out / (name + '.v')
        mutated.write_text(start + marker + logic.replace(old, new) + 'endmodule' + end)
        log = out / (name + '.log')
        with log.open('w') as stream:
            run = sp.run([sys.executable, CHECK, before, mutated, out/name, kind],
                         stdout=stream, stderr=sp.STDOUT)
        if not run.returncode or 'proof did fail' not in log.read_text():
            raise ValueError(f'{name}: expected SAT counterexample, inspect {log}')
        print(f'PASS rejected {name}')


if __name__ == '__main__':
    main()
