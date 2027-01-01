#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Passive FIFO counters in the local mixed MII simulation. No payload logging."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'network-20261230/mix'))
import traffic

UNITS = ('u6m', 'open6m', 'n6m', 's6m', 'sync.engine.st')


def watch(unit):
    fifo = f'dut.core.{unit}_chan'
    label = unit.split('.')[-1]
    return f"""
    generate if (1) begin : watch_{label}
        integer sent=0, received=0, stall=0, full=0, refill=0, push_tail=0;
        wire push = {fifo}.tx_valid && {fifo}.tx_ready;
        wire pop = {fifo}.rx_valid && {fifo}.rx_ready;
        always @(posedge {fifo}.clk) if (!{fifo}.rst) begin
            if (sent-received !== (0+{fifo}.head_v+{fifo}.tail_v))
                $fatal(1, "FIFO accounting {label}");
            if (push) sent <= sent+1;
            if (pop) received <= received+1;
            if ({fifo}.stalled) stall <= stall+1;
            if ({fifo}.tail_v) full <= full+1;
            if (push && pop) refill <= refill+1;
            if (push && {fifo}.stalled) push_tail <= push_tail+1;
        end
        final $display("O02 {label} %0d %0d %0d %0d %0d %0d",
                       sent,received,stall,full,refill,push_tail);
    end endgenerate
    """


def main(top, work):
    work.mkdir(parents=True)
    traffic.MONITOR += ''.join(map(watch, UNITS))
    rows = []
    for phase in (8, 21):
        folder = work / str(phase)
        traffic.build(top, folder, phase)
        for case in traffic.CASES:
            lines = traffic.simulate(folder, case)
            traffic.inspect(lines, case, phase, True)
            counts = [line.split()[1:] for line in lines if line.startswith('O02 ')]
            assert sorted(c[0] for c in counts) == sorted(u.split('.')[-1] for u in UNITS)
            for unit, *fields in sorted(counts):
                sent, received, stall, full, refill, tail = map(int, fields)
                assert sent == received and full >= tail and sent >= tail + refill
                rows.append([phase, case, unit, sent, received, stall, full, refill, tail])
    with (work / 'channels.csv').open('w', newline='') as stream:
        writer = csv.writer(stream, lineterminator='\n')
        writer.writerow('phase,case,unit,push,pop,stalled_cycles,full_cycles,push_pop,push_tail'.split(','))
        writer.writerows(rows)


if __name__ == '__main__':
    if len(sys.argv) != 3 or not __debug__:
        sys.exit('usage: python3 channels.py path/to/arty_top.v fresh_work_dir')
    main(*(Path(p).resolve() for p in sys.argv[1:]))
