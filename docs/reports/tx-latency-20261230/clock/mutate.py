#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Require real counterexamples on altered copies of the schedule."""
from pathlib import Path
import subprocess
import sys
import tempfile

CASES = (
    ('clock_stuck', 'phase <= (~phase);', 'phase <= phase;'),
    ('one_stage', 'stable <= sample;', 'stable <= phase;'),
    ('continuous', 'tick ? next_w : queued', 'next_w'),
    ('no_ifg', "body_rw} + 19'h18", "body_rw} + 19'hc"),
    ('late_length', 'queued - work', 'remaining - work'),
    ('missing_cmac', 'signed_rw ? 16', "1'b0 ? 16"),
    ('wrap', "assign queued = ((total > 19'hffff", "assign queued = ((total > 19'h7ffff"),
)


def main(root):
    if not (root/'slot_prove/PASS').is_file():
        raise SystemExit('Run the unmodified proof first')
    source = (root/'slot.v').read_text()
    recipe = (root/'slot.sby').read_text().replace('mode prove', 'mode bmc')
    recipe = recipe.replace('prove: depth 6', 'prove: depth 13')
    for name, old, new in CASES:
        if source.count(old) != 1:
            raise ValueError(f'{name} has no unique replacement')
        with tempfile.TemporaryDirectory() as work:
            folder = Path(work)
            (folder/'slot.v').write_text(source.replace(old, new))
            (folder/'contract.sv').write_bytes((root/'contract.sv').read_bytes())
            (folder/'mutant.sby').write_text(recipe)
            result = subprocess.run(['sby', '-f', 'mutant.sby', 'prove'], cwd=folder,
                                    text=True, capture_output=True, timeout=60)
            if (not result.returncode or not (folder/'mutant_prove/FAIL').exists()
                    or 'Assert failed in contract:' not in result.stdout
                    or not list((folder/'mutant_prove').rglob('*.vcd'))):
                raise RuntimeError(name + '\n' + result.stdout[-1600:] + result.stderr)
            print(name, 'detected', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
