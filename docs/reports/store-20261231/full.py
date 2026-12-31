#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the compact and instrumented TX stores across the full MII phase."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
DEBUG = HERE.parents[2]/'rtl/hdl/arty_debug_sfd.v'


def simulate(job):
    exe, phase = job
    result = subprocess.run(['vvp', exe, f'+phase={phase}'], capture_output=True,
                            text=True, timeout=30)
    if result.returncode:
        raise ValueError(result.stdout[-250:] + result.stderr[-250:])
    row, = [s for s in result.stdout.splitlines() if re.fullmatch(r'\d+(,\d+){7}', s)]
    data = list(map(int, row.split(',')))
    if data[:5] != [phase, 4313, 173, 173, 13] or min(data[5:]) <= 0:
        raise ValueError(row)
    return row


def main(compact, instrumented, work):
    work.mkdir(parents=True)
    executables = []
    for name, top in [('compact', compact), ('sfd', instrumented)]:
        exe = work/name
        subprocess.run(['iverilog', '-g2012', '-s', 'full_store', '-o', exe, top,
                        DEBUG, HERE/'full.sv'], check=True)
        executables.append(exe)
    cases = [(exe, phase) for phase in range(40) for exe in executables]
    print('phase_ns,words,frames,stamps,rewinds,full_cycles,cookie_cycles,tx_stalls')
    with ThreadPoolExecutor(4) as pool:
        rows = list(pool.map(simulate, cases))
    for plain, debug in zip(rows[::2], rows[1::2]):
        if plain != debug:
            raise ValueError((plain, debug))
        print(plain)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
