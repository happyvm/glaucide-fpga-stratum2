#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Require real counterexamples, independent of the four induction lemmas."""
from pathlib import Path
import subprocess
import sys
import tempfile

CASES = (
    ('withdrawal', '(clock_li == armed)', "((clock_li == armed) | (clock_li == 0))"),
    ('late_vote', "(clock_li == 2'h2) & (~deletion)", "(clock_li == 2'h2)"),
    ('competing_servo', '(~servo_pulse)', "1'b1"),
    ('consumption', "(~consumed) | (boundary != consumed_boundary)", "1'b1"),
    ('announcement', "(li == 2'h2) & (~deletion)", "(li == 2'h2)"),
    ('generation', 'assign leaps_data = time_rw[15:0];', 'assign leaps_data = time_rw[16:1];'),
    ('sign', "assign delta = ((armed == 2'h1)", "assign delta = ((armed == 2'h2)"),
)


def main():
    proof = Path(sys.argv[1])
    if not (proof / 'deadline_prove/PASS').is_file():
        raise SystemExit('Run the unmodified proof first')
    src = (proof / 'controller.v').read_text()
    spec = (proof / 'deadline.sv').read_text()
    # The only check here is the port behaviour reachable from reset.
    spec = spec[:spec.index('            // These are assertions')] + spec[spec.index('            assert (command == expected);'):]
    for name, old, new in CASES:
        if src.count(old) != 1:
            raise RuntimeError(f'{name} has no unique replacement')
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder / 'controller.v').write_text(src.replace(old, new))
            (folder / 'deadline.sv').write_text(spec)
            recipe = (proof / 'deadline.sby').read_text().replace('mode prove', 'mode bmc')
            (folder / 'bad.sby').write_text(recipe)
            result = subprocess.run(['sby', '-f', 'bad.sby', 'prove'], cwd=folder,
                                    text=True, capture_output=True, timeout=60)
            if (not result.returncode or not (folder / 'bad_prove/FAIL').exists()
                    or 'Assert failed in deadline:' not in result.stdout):
                raise RuntimeError(name + '\n' + result.stdout[-1600:] + result.stderr)
            print(name, 'detected', flush=True)


if __name__ == '__main__':
    main()
