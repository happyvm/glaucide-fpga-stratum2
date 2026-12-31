#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolated simulation variant. Only valid for the classic NTP test corpus."""
import csv
from pathlib import Path
import sys
from window import HERE, CASES, bench, build_v8
from deadline import check
from limits import PATTERNS

# The wire transmit fraction spans bytes 86..89 in IPv4 and 106..109 in IPv6.
# Registered read like cookie_head. The benchmark excludes interleaved mode.
ALTERNATIVE = """
  reg [31:0] predicted [0:63];
  reg [31:0] predicted_head = 0;
  reg [15:0] upper = 0, lower = 0;
  always @(posedge clk) begin
    if (wr && word_pos == (ip6 ? 26 : 21)) upper <= lo;
    if (wr && word_pos == (ip6 ? 27 : 22)) lower <= hi;
    if (commit) predicted[cookie_wr[5:0]] <= {upper, lower};
    predicted_head <= predicted[cookie_rd[5:0]];
  end
  wire [31:0] shifted = now[31:0] - predicted_head + 32'd429;
  wire outside = shifted > 32'd858;
  assign reject_w = (watch && (pending || (sfd_e && outside)) && reply && !launched);
"""


def experiment(top, work):
    work.mkdir(parents=True, exist_ok=True)
    target = work / 'experiment.v'
    assert top != target.resolve()
    text = bench.replace_one(top.read_text(),
        '  assign reject_w = (((watch & (pending | (sfd_e & late))) & reply) & (~launched));',
        ALTERNATIVE)
    target.write_text(text)
    return target


def main():
    if not __debug__:
        raise SystemExit("Run with Python assertions enabled")
    old, top, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    variant = experiment(top, work)
    bench.CLOCK = bench.replace_one(bench.CLOCK, "reg [63:0] steps;", "reg [255:0] steps;")
    bench.CLOCK = bench.replace_one(bench.CLOCK, "pos < 64", "pos < 256")
    bench.CASES.update(PATTERNS)
    for case, (target, prior, positions, pause) in CASES.items():
        bench.CASES[case] = ([prior], positions, pause)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('phase_ns case pending cadence_drop comparison_drop over_100 kept_over_100 dropped_within_100 max_kept_ns'.split())
    for phase in (8, 21):
        folder = work / str(phase)
        build_v8(variant, folder, phase)
        reference = work / f"base-{phase}"
        bench.build(old, reference, phase)
        for case in bench.CASES:
            lines = bench.simulate(folder, case)
            controls = None
            if case in CASES or case in PATTERNS:
                baseline = bench.simulate(reference, case)
                controls = list(bench.inspect(baseline, case, phase))
            rows = check(lines, case, phase, controls, absolute=True)
            sent = [r for r in rows if r['confirmed_ns'] is not None]
            errors = [abs(r['internal_error_ns']) for r in rows]
            wrong = sum(abs(r['internal_error_ns']) > 100 for r in sent)
            excess = sum(abs(r['internal_error_ns']) <= 100 for r in rows if r not in sent)
            assert len(rows) == 10 and wrong == excess == 0
            writer.writerow([phase, case, sum(r['pending'] for r in rows),
                             sum(r['pending'] or r['drift_cycles'] >= 9 for r in rows),
                             len(rows)-len(sent), sum(e > 100 for e in errors),
                             wrong, excess, max(abs(r['internal_error_ns']) for r in sent)])
            sys.stdout.flush()


if __name__ == '__main__':
    main()
