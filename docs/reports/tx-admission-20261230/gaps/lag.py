#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the released logic and two cumulative delay models in scratch RTL."""
import csv
from pathlib import Path
import sys

from window import repeated, variant as sliding

# One SYS sample of tolerance every 1024 TX edges. Nominal MII periods
# contain three absent samples followed by one change of phase.
COUNTER = """  reg [9:0] age_quanta = 0;
  reg restart_lag = 0;
  always @(posedge clk) begin
    if (rst) begin
      age_quanta <= 0;
      restart_lag <= 0;
    end else if (watch) begin
      if (tick) age_quanta <= age_quanta + 1'b1;
      restart_lag <= gap;
    end
  end
  wire [2:0] allowance = (&age_quanta) ? 4 : 3;
"""


def variant(top, work):
    source = top.read_text()
    decl = "  assign gap = ((watch & (~tick)) & (quiet == 3'h7));"
    reset = "if ((watch & tick)) begin\n        quiet <= 0;"
    assert source.count(decl) == source.count(reset) == 1
    work.mkdir(parents=True, exist_ok=True)
    path = work / 'arty_top.v'
    assert path.resolve() != top.resolve()
    before = "  wire take_sfd;"
    assert source.count(before) == 1
    source = source.replace(before, before + "\n" + COUNTER)
    path.write_text(source.replace(reset, """if ((watch & tick)) begin
        quiet <= (restart_lag || quiet <= allowance) ? 0 : quiet - allowance;"""))
    return path


def main():
    top, work = [Path(arg).resolve() for arg in sys.argv[1:]]
    paths = dict(v7=top, window=sliding(top, work/'window'), lag=variant(top, work/'lag'))
    repeated.CLOCK = repeated.CLOCK.replace('reg [31:0] targets, steps;', 'reg [31:0] targets; reg [63:0] steps;')
    repeated.CLOCK = repeated.CLOCK.replace('pos < 32', 'pos < 64')
    repeated.CASES['arp15'] = ([3], list(range(1, 60, 4)), 10)
    repeated.CASES['arp8'] = ([3], list(range(1, 64, 8)), 20)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('variant,phase_ns,case,extra_ns,pauses,first_hold_ns,gaps,dropped,max_visible,errors_over_100,max_abs_ns,recovery_ns'.split(','))
    for name, path in paths.items():
        for phase in (8, 21):
            folder = work / name / str(phase)
            repeated.build(path, folder, phase)
            cases = ['arp15', 'arp8']
            if name == 'lag':
                cases += ['control', 'short', 'short30', 'short20', 'dense20', 'dense10',
                          'before', 'after', 'neighbors']
            for case in cases:
                lines = repeated.simulate(folder, case)
                rows = list(repeated.inspect(lines, case, phase))
                targets, steps, duration = repeated.CASES[case]
                dropped = [r for r in rows if r['status'] == 'drop']
                errors = [abs(r['t3_pin_ns']) for r in rows if r['t3_pin_ns'] is not None]
                assert len(rows) == 22 and len(errors) >= 2
                assert all(r['status'] == 'ok' for r in rows[-2:])
                gaps = sum(line.startswith('X02 GAP ') for line in lines)
                if case.startswith('arp'):
                    assert rows[2]['token'] == 'a' and rows[3]['token'] == 'n6'
                    assert rows[3]['commit_ns'] < rows[2]['first_stop_ns']
                    assert rows[2]['status'] == 'ok'
                    if name != 'lag':
                        assert not gaps and not dropped and rows[3]['t3_pin_ns'] < -100
                    else:
                        assert rows[3]['status'] == 'drop'
                if name == 'lag':
                    expected = {'control': [], 'arp15': [4], 'arp8': [4],
                                'before': [1, 4, 8, 11, 15], 'after': [11, 15],
                                'neighbors': [4, 8, 11, 15, 18]}.get(case, [1, 8])
                    assert [r['index'] for r in dropped] == expected
                    assert len(errors) == 10 - len(expected)
                    assert max(errors) <= 100
                writer.writerow([name, phase, case, duration, len(steps),
                                 min((r['first_stop_ns'] for r in rows if r['stops']), default=None),
                                 gaps, ' '.join(str(r['index']) for r in dropped),
                                 max((r['visible_nibbles'] for r in dropped), default=0),
                                 sum(e > 100 for e in errors), max(errors), max(errors[-2:])])
                sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
