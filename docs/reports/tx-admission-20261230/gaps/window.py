#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Experimental SYS-only eight-interval monitor on a temporary Arty netlist."""
import csv
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'repeated'))
import repeated

WATCH = """  reg [20:0] past_quiet = 0;
  reg [5:0] total_quiet = 0;
  always @(posedge clk) begin
    if (rst) begin
      past_quiet <= 0;
      total_quiet <= 0;
    end else if (watch && tick) begin
      past_quiet <= {past_quiet[17:0], quiet};
      total_quiet <= total_quiet - past_quiet[20:18] + quiet;
    end
  end
  wire [5:0] misses_in_window = total_quiet + quiet;
  assign gap = watch && !tick && (quiet == 7 || misses_in_window >= 28);"""


def variant(top, work):
    source = top.read_text()
    old = "  assign gap = ((watch & (~tick)) & (quiet == 3'h7));"
    hold = 'if (((watch & (~tick)) & (~gap))) begin'
    assert source.count(old) == source.count(hold) == 1
    work.mkdir(parents=True, exist_ok=True)
    path = work / 'arty_top.v'
    assert path.resolve() != top.resolve()
    path.write_text(source.replace(old, WATCH).replace(hold, 'if (watch && !tick && quiet != 7) begin'))
    return path


def main():
    top, work = [Path(arg).resolve() for arg in sys.argv[1:]]
    path = variant(top, work)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns,case,extra_ns,pauses,gaps,target_drop,other_drop,max_visible,errors_over_100,max_abs_ns,recovery_ns'.split(','))
    for phase in (8, 21):
        folder = work / str(phase)
        repeated.build(path, folder, phase)
        for case in ('control', 'short', 'short30', 'short20', 'dense20', 'dense10',
                     'before', 'after', 'neighbors'):
            lines = repeated.simulate(folder, case)
            rows = list(repeated.inspect(lines, case, phase))
            targets, steps, duration = repeated.CASES[case]
            dropped = [r for r in rows if r['status'] == 'drop']
            direct = [r for r in dropped if r['index'] in targets]
            errors = [abs(r['t3_pin_ns']) for r in rows if r['t3_pin_ns'] is not None]
            assert len(rows) == 22 and len(errors) >= 2
            assert all(r['status'] == 'ok' for r in rows[-2:])
            gaps = sum(line.startswith('X02 GAP ') for line in lines)
            if case in ('short', 'short30', 'dense20', 'dense10'):
                assert len(direct) == 2 and max(errors) <= 100
            elif case in ('control', 'short20'):
                assert not gaps and not dropped
            writer.writerow([phase, case, duration, len(steps), gaps,
                             len(direct), len(dropped)-len(direct),
                             max((r['visible_nibbles'] for r in dropped), default=0),
                             sum(e > 100 for e in errors), max(errors), max(errors[-2:])])
            sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
