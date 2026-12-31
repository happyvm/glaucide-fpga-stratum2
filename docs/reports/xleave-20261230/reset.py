#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Reset the split MII top between network confirmation and the end of TX_EN."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

from replay import LEAP, TB, decode, ordinary_flags, stimulus
from score import verify

HERE = Path(__file__).resolve().parent
BENCH = r"""
    repeat (1230) @(negedge rx);
    for (integer k = 1; k <= 5; k = k + 1) begin
      $display("NEXT %0d", k);
      $fflush();
      if ($fscanf(32'h80000000, "%d", n) != 1 || n != k)
        $fatal(1, "invalid stimulus number");
      feed("batch.hex");
      if (k == 2) begin
        @(posedge net);
        while (!dut.core.server.record_stamp) @(posedge net);
        if (!tx_en) $fatal(1,"expected early acknowledgement");
        $display("RECORD %0d %h", $time, dut.core.server.tx_stamp);
        #(cut);
        $display("CUT %0d %b", $time, tx_en);
        rst = 1;
        repeat (12) @(negedge rx);
        $display("RESTART");
        rst = 0;
        repeat (1280) @(negedge rx);
      end else repeat (870) @(negedge rx);
    end
    $display("NEXT 6");
    $finish;
  end
  initial if (!$value$plusargs("cut=%d", cut)) $fatal(1, "missing cut");
  initial #1000000 $fatal(1, "reset timeout");
endmodule
"""


def build(folder, top):
    source = TB.read_text().replace('integer fd, n;', 'integer fd, n, cut;')
    source = source[:source.index('    feed("mii.hex");')] + BENCH
    (folder / 'tb.sv').write_text(source)
    # Bootstrap twice. Move forward five seconds after reset so that both
    # cookies would still be young enough if the reset failed to clear them.
    leap = LEAP.read_text().replace('    @(negedge `TB.rst);', '    forever begin\n    @(negedge `TB.rst);')
    leap = leap.replace('    `STATE.leap_vote = li[1:0];', '''    `STATE.leap_vote = li[1:0];
    target = target + 5;
    end''')
    (folder / 'boot.sv').write_text(leap)
    # Only the complete post-reset service interval enters the normal scorer.
    watch = (HERE / 'watch.sv').read_text()
    watch = watch.replace('if (`TBX.rst && active) $fatal(1,"X02 expects one service interval");',
                          'if (`TBX.rst) begin active = 0; last_rx = 0; last_tx = 0; end')
    (folder / 'restart.sv').write_text(watch)
    subprocess.run(['iverilog', '-g2012', *ordinary_flags(top), '-DCHECK_METADATA', '-s', 'arty_channels_tb',
                    '-s', 'observe', '-s', 'x02_watch', '-o', 'sim', top, 'tb.sv',
                    'boot.sv', 'restart.sv'], check=True, cwd=folder)


def trial(folder, ip, signed, cut, control):
    path = folder / f'reset-{ip}-{int(signed)}-{cut}.log'
    lines, cookies, stamps = [], [0], [0]
    # Two classic replies, replay both cookies after reset, consume the
    # first newly confirmed pair after its promotion to the second way.
    refs = (0, 0, 2, 1, 3)
    cmd = ['timeout', '120s', 'vvp', 'sim', '+li=0', f'+cut={cut}']
    cursor = 0
    with subprocess.Popen(cmd, cwd=folder, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                          text=True) as proc:
        try:
            for raw in proc.stdout:
                line = raw.rstrip()
                lines.append(line)
                if line.startswith(('FATAL:', 'ERROR:')):
                    raise RuntimeError(line)
                if not line.startswith('NEXT '):
                    continue
                n = int(line.split()[1])
                batch = lines[cursor:-1]
                if n == 3:
                    batch = batch[:batch.index('RESTART')]
                    record, = [l.split() for l in batch if l.startswith('RECORD ')]
                    trigger, = [l.split() for l in batch if l.startswith('CUT ')]
                    assert int(trigger[1]) - int(record[1]) == cut
                    assert int(trigger[2]) == int(cut < 193)
                    pair = int(record[2], 16)
                    cookie, stamp = pair >> 64, pair & ((1 << 64) - 1)
                    assert cookie and stamp
                    observed, = [l.split() for l in batch if l.startswith('X02 NET ')]
                    assert int(observed[2]) == int(record[1]) and int(observed[4], 16) == pair
                    assert int(observed[6], 16) & 2
                    wire = [int(l.split()[2], 16) for l in batch if l.startswith('TX ')]
                    if control is None:
                        assert (cookie, stamp) == decode(batch, ip, request, False, 0)
                        control = wire
                    assert wire == control[:len(wire)]
                    missing = len(control) - len(wire)
                    assert missing == max(0, (193 - cut) // 40), (cut, missing)
                    cookies.append(cookie)
                    stamps.append(stamp)
                elif n > 1:
                    cookie, stamp = decode(batch, ip, request, n == 6, stamps[refs[n - 2]])
                    assert cookie not in cookies
                    if n > 3:
                        assert all(0 < (cookie - saved) % (1 << 64) < 2048 << 32 for saved in cookies[1:3])
                    cookies.append(cookie)
                    stamps.append(stamp)
                assert n == len(cookies)
                if n <= 5:
                    cursor = len(lines)
                    request = stimulus(folder, ip, signed, 'chain', n, cookies[refs[n-1]])
                    print(n, file=proc.stdin, flush=True)
            assert proc.wait() == 0 and len(cookies) == 6
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
            path.write_text('\n'.join(lines) + '\n')
    result = verify(lines[lines.index('RESTART') + 1:])
    assert result['server'] == 3 and result['old_hits'] == result['hits'] == 1
    return control, dict(ip=ip, signed=int(signed), delay_ns=cut, tx_en=trigger[2],
                         lost_nibbles=missing, rejected=2, fresh_hits=result['hits'])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Python assertions must be enabled')
    args.work.mkdir(exist_ok=True, parents=True)
    build(args.work, args.top.resolve())
    writer = None
    for ip in (4, 6):
        for signed in (False, True):
            control = None
            for cut in (210, 3, 43, 83, 123, 163):
                control, row = trial(args.work, ip, signed, cut, control)
                if writer is None:
                    writer = csv.DictWriter(sys.stdout, row, lineterminator='\n')
                    writer.writeheader()
                writer.writerow(row)
                sys.stdout.flush()


if __name__ == '__main__':
    main()
