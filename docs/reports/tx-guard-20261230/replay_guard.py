#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay lot 9 input frames and compare leap timing, not just output counts."""
import argparse
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / 'discipline-20261230/txsfd'
sys.path[:0] = [str(BASE), str(HERE.parents[2])]
import sweep as bench

if not __debug__:
    raise SystemExit('Enable Python assertions for the MII scoreboard')


def build(work, top):
    work.mkdir(parents=True, exist_ok=True)
    tb = bench.TB.read_text().split('    feed("mii.hex");')[0] + (BASE / 'drive.svh').read_text()
    (work / 'tb.sv').write_text(tb)
    subprocess.run(['iverilog', '-g2012', '-DSERVO_EPOCH', '-DCHECK_METADATA',
                    '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'path_events',
                    '-s', 'x02_watch', '-s', 'tx_track', '-s', 'guard_edges', '-o', 'sim',
                    top, 'tb.sv', HERE / 'guard.sv',
                    bench.step_mii.LEAP, bench.EARLY / 'step_mii.sv', bench.X / 'watch.sv', BASE / 'tx.sv'],
                   cwd=work, check=True)


def simulate(work, ip, signed, li, name, ticks, cookie=0):
    cmd = ['vvp', 'sim', f'+li={li}', f'+ticks={ticks}']
    if cookie:
        bench.request(work, ip, signed, 1)
        (work / 'batch.hex').rename(work / 'warm.hex')
        cmd.append('+warm')
    if name == 'load':
        cmd.append('+load')
    req, _ = bench.request(work, ip, signed, 2, cookie, name == 'load')
    run = subprocess.run(cmd, input='1\n' if cookie else '', cwd=work, timeout=60,
                         text=True, capture_output=True)
    path = work / f'{ip}-{signed}-{li}-{name}.log'
    path.write_text(run.stdout)
    assert run.returncode == 0 and not run.stderr and 'ERROR:' not in run.stdout, (path, run.stderr)
    lines = run.stdout.splitlines()
    stats = bench.score.verify(lines)
    if name == 'load':
        tx = [(int(t), int(value, 16)) for _, _, t, value in
              (s.split() for s in lines if s.startswith('X02 TX '))]
        echoes = [(4, bench.replay.ipv4.IPv4Packet.parse(frame[14:-4]).payload)
                  for _, _, frame in bench.score._wire(tx, True)
                  if frame[12:14] == bytes.fromhex('0800') and frame[23] == 1]
        assert echoes == req[-1]
    return lines, stats, req


def rows(lines, prefix):
    return [s[len(prefix):].split() for s in lines if s.startswith(prefix)]


def events(lines, kind):
    return [t for t, event, *_ in rows(lines, 'EV ') if event == kind]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    build(work, args.rtl.resolve())
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('ip signed li scenario preload requests guard_on_ns step_ns epoch_net_ns guard_off_ns '
                    'commits confirmations'.split())
    with (HERE / 'cookies.csv').open() as source:
        cookies = {(int(ip), int(sign), int(li)): int(cookie, 16)
                   for ip, sign, li, cookie in list(csv.reader(source))[1:]}
    with (BASE / 'results.csv').open() as source:
        trials = list(csv.DictReader(source))
    assert len(trials) == 92
    for row in trials:
        ip, signed, li, ticks = (int(row[k]) for k in ('ip', 'signed', 'li', 'preload'))
        name = row['scenario']
        cookie = cookies[ip, signed, li] if name == 'history' else 0
        lines, stats, _ = simulate(work, ip, signed, li, name, ticks, cookie)
        decisions = events(lines, 'done,')
        assert len(decisions) == 1 + bool(cookie)
        assert not any(stats[k] for k in ('server', 'hits', 'saves', 'rewinds'))
        assert not list(bench.sent(lines)) and not rows(lines, 'RECORD ')
        assert all(not events(lines, k) for k in ('commit_ntp', 'meta', 't3', 'save', 'consume'))
        assert events(lines, 'step') == ([row['step_ns']] if li else [])
        assert events(lines, 'epoch')[1:] == ([row['epoch_net_ns']] if li else [])
        assert len(rows(lines, 'NOTICE ')) == len(rows(lines, 'ISSUE ')) == int(bool(li))
        if li:
            (apply,) = rows(lines, 'APPLY ')
            assert apply[0] == row['step_ns']
            assert int(apply[1], 16) == ((-1 if li == 1 else 1) << 64) % (1 << 96)
        (start, high), (end, low) = rows(lines, 'GUARD ')
        assert (high, low) == ('1', '0')
        assert int(start) < int(decisions[0]) <= int(decisions[-1]) < int(end)
        if li:
            assert int(start) < int(row['step_ns']) < int(row['epoch_net_ns']) < int(end)
        writer.writerow([ip, signed, li, name, ticks, len(decisions), start, row['step_ns'],
                         row['epoch_net_ns'], end, stats['server'], len(rows(lines, 'RECORD '))])
        sys.stdout.flush()


if __name__ == '__main__':
    main()
