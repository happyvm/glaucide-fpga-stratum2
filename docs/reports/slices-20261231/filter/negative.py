#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Require observable differences, without comparing state or internal arithmetic."""
from pathlib import Path
import re
import sys
import subprocess

HERE = Path(__file__).resolve().parent


def negative(work):
    trial = (work/'trial.v').read_text()
    zero = "        macc <= 80'b" + '0'*80 + ';'
    start = "      if ((s_age & age_done)) begin\n        st <= 4'b0100;\n"
    for label, old, new in [
        ('carry_age', start+zero, start),
        ('lose_squares', 'if (pick_j) begin', 'if (pick_j) begin\n'+zero),
        ('skip_cycle', "st <= (mk ? 4'b0111", "st <= (mk ? 4'b0100"),
    ]:
        if trial.count(old) != 1:
            raise ValueError(label)
        (work/f'{label}.v').write_text(trial.replace(old,new))
        subprocess.run(['iverilog', '-g2012', '-DOUTPUTS_ONLY', '-s', 'compare', '-o', label,
                        'gold.v', f'{label}.v', HERE/'compare.sv'], check=True, cwd=work)
        result = subprocess.run(['vvp', label, '+stall=0'], cwd=work, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=60)
        mismatch = re.search(r'output mismatch or unknown at (\d+)', result.stdout)
        if result.returncode != 1 or not mismatch:
            raise ValueError(label, result.stdout)
        print(label, 'rejected at cycle', mismatch[1])


if __name__ == '__main__':
    negative(Path(sys.argv[1]))
