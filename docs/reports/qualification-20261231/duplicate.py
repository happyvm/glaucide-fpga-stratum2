#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive a single clock step, using real signed packets for both T2 stamps."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys

from steps import probe


def run(job):
    top, work, phase = job
    folder = work / str(phase)
    # Feed the step command. Leave the counter, server, RAM and timestamps alone.
    injection = '  reg [63:0] back_ticks; reg [95:0] step_word;\n' + probe.positions.replace_one(
        probe.old.INJECT, "force dut.core.step = 96'hffffffff0000000000000000;", """
      begin
        if (!$value$plusargs("back=%h",back_ticks)) $fatal(1,"missing delta");
        step_word = { -back_ticks, 32'd0 };
        force dut.core.step = step_word;
      end""")
    reference = probe.prepare(top, folder, phase, injection)
    ref = probe.score._events(reference)
    first, second = [d[5] for d in ref['DEC']]
    at = ref['CAP'][1][0] + 10
    rows = []
    for offset in (-1, 0, 1):
        back = second - first - offset
        assert 0 < back < probe.Q
        lines = probe.old.shifted(folder, at, -1, [f'+back={back:x}'])
        result = probe.inspect(lines, reference, at, -1, back, idle_limit_ns=100)
        event = probe.score._events(lines)
        assert [d[5] for d in event['DEC']] == [first, first + offset]
        assert event['T3'][1][1] != first + offset
        rows.append([phase, at, back, offset, *result[-2:]])
        (folder/f'{at}--1.log').rename(folder/f'delta-{offset}.log')
    return rows


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    top, work = [Path(p).resolve() for p in sys.argv[1:]]
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns step_at_ns backwards_ticks t2_delta_ticks li stratum'.split())
    with ProcessPoolExecutor(max_workers=4) as pool:
        for rows in pool.map(run, [(top, work, phase) for phase in (2, 12, 24, 34)]):
            writer.writerows(rows)
