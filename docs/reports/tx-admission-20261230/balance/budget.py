#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Stress the header deadline independently of FCS acceptance on a scratch copy."""
from pathlib import Path
import csv
import subprocess
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / 'tx-expiry-20261230/queue'))
from train import build, inspect, score, stimulus, Q
from positions import replace_one

PROBE = """
  integer pause_net, left_net = 0;
  initial if (!$value$plusargs("stall_net=%d", pause_net)) $fatal(1);
  wire first_valid;
  wire block_output = left_net > 0;
  assign ef_tx_valid = first_valid && !block_output;
  always @(posedge clk_net) if (!rst_net) begin
    if (route.take) begin
      if (route.pending || route.other || reserve || left_net) $fatal(1, "not idle");
      left_net <= pause_net;
      $display("BUDGET start %0d", $time);
    end else if (left_net > 0) left_net <= left_net - 1;
    if (tx_arb.take_h && !tx_arb.t0) begin
      if (!reserve) $fatal(1, "late header");
      $display("BUDGET eth %0d", $time);
    end
    if (finished && body_len > 60) $display("BUDGET finish %0d", $time);
    if (finished && block_output) $fatal(1, "FCS accepted through closed gate");
    if (route.hold == 1) $display("BUDGET limit %0d", $time);
  end
"""


def main():
    top, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    work.mkdir(parents=True, exist_ok=True)
    text = replace_one(top.read_text(), '  wire ef_tx_ready;', '  wire ef_tx_ready;\n' + PROBE)
    text = replace_one(text, '.out_valid(ef_tx_valid),', '.out_valid(first_valid),')
    text = replace_one(text, '.out_ready(ef_tx_ready),', '.out_ready(ef_tx_ready && !block_output),')
    text = replace_one(text, "  assign ahead = ((new_poll > poll_wait) ? new_poll : poll_wait);", """
  integer artificial_delay;
  initial if (!$value$plusargs("wait_net=%d", artificial_delay)) $fatal(1);
  assign ahead = artificial_delay[7:0];""")
    model = work / 'budget.v'
    model.write_text(text)
    build(model, work, True)
    plan = ['n4', 's6', 's4', 'n6']
    echoes = stimulus(work/'mii.hex', plan, 0, 1000)
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow('delay_net,stall_net,profile,grant_ns,header_net,margin_net,fcs_net,t3_sfd_ns'.split(','))
    for delay in (0, 64, 192):
        for stall in (0, 500):
            log = work/f'{delay}-{stall}.log'
            args = ['vvp', 'sim', '+li=0', '+ticks=3000000', '+hold=0', '+position=0',
                    f'+wait_net={delay}', f'+stall_net={stall}']
            with log.open('w') as stream:
                subprocess.run(args, cwd=work, stdout=stream, stderr=subprocess.STDOUT, check=True, timeout=100)
            lines = log.read_text().splitlines()
            assert inspect(lines, plan, echoes, 0, 4000)[3:6] == [4, 5, 0]
            ev = score._events(lines)
            def events(stage):
                return [int(line.split()[2]) for line in lines if line.startswith(f'BUDGET {stage} ')]
            starts, headers, tails = map(events, ('start', 'eth', 'finish'))
            assert events('limit') == [start + 352*20 for start, tail in zip(starts, tails, strict=True)
                                       if tail >= start + 352*20]
            for k, (token, start, hdr, tail) in enumerate(zip(plan, starts, headers, tails, strict=True)):
                cycles = delay + (146 if token[0] == 's' else 21)
                assert hdr == start + 20*cycles and cycles < 352
                assert tail > hdr and (tail - start) % 20 == 0
                error = round((ev['T3'][k][1] - ev['CAP'][k+1][-1])*1e9/Q, 3)
                if stall:
                    assert tail > start + 500*20 and error < -100
                else:
                    fcs = {'n4': 49, 'n6': 54, 's4': 179, 's6': 184}[token]
                    assert tail == start + 20*(delay + fcs)
                    assert abs(error) <= 100
                out.writerow([delay, stall, token, start, cycles, 352-cycles, (tail-start)//20, error])
            sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
