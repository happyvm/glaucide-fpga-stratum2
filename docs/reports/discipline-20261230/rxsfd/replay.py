#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Time the MII SFD, RX sample, epoch tagging and NTP reply around a real leap command."""
import argparse
from collections import defaultdict
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(p for p in HERE.parents if (p / 'tools/mixed/check_arty_channels.py').is_file())
sys.path.insert(0, str(ROOT))
from tools.mixed.check_arty_channels import TB
from tools.mixed.check_server_cmac import KEYS

STEPS = ROOT / 'docs/reports/clock-step-20261230'
sys.path.insert(0, str(STEPS))
import step_mii

# Public synthetic fixture, key ID encoded as a 128-bit integer.
KEYS[1] = f'{1:032x}'
INCR = (1 << 64) // 100_000_000
MASK64 = (1 << 64) - 1
MASK96 = (1 << 96) - 1
BIAS = (115 * (1 << 32) + 500_000_000) // 1_000_000_000


def build(top, work, phase):
    work.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text()
    edge = 'begin #2; forever #20 rx'
    assert tb.count(edge) == 1
    (work / 'tb.sv').write_text(tb.replace(edge, f'begin #{phase}; forever #20 rx'))
    flags = ['-DTX_GUARD'] if 'reg [4:0] tx_guard' in top.read_text() else []
    subprocess.run(['iverilog', '-g2012', *flags, '-DGLAUCIDE_SEPARATE_PHY_RESET', '-DCHECK_METADATA',
                    '-DSERVO_EPOCH', '-s', 'arty_channels_tb', '-s', 'observe',
                    '-s', 'path_events', '-s', 'rx_observe', '-o', 'sim', top, 'tb.sv',
                    step_mii.LEAP, STEPS / 'step_mii.sv', HERE / 'watch.sv'],
                   check=True, cwd=work, timeout=60)


def simulate(work, phase, ip, signed, li, ticks):
    stem = f'{phase}-{ip}-{int(signed)}-{li}-{ticks}'
    proc = subprocess.run(['vvp', 'sim', f'+ticks={ticks}', f'+li={li}'],
                          cwd=work, text=True, capture_output=True, timeout=120)
    log = proc.stdout
    (work / f'{stem}.log').write_text(log + proc.stderr)
    if proc.returncode or 'ERROR:' in log:
        raise RuntimeError(f'{stem} failed\n' + log[-2000:] + proc.stderr)
    events, replies = step_mii.decode(log, ip, signed)
    probes = defaultdict(list)
    for line in log.splitlines():
        if line.startswith('RX '):
            _, name, *values = line.split()
            probes[name].append(tuple(map(int, values)))

    def at(name, i=0):
        return probes[name][i][0]

    for name in ['launch', 'sample', 'ingress', 'push', 'pop', 'capture', 'give', 'take', 'decision']:
        assert len(probes[name]) == 2, (name, stem, probes[name])
    assert len(probes['boot']) == 1
    assert at('boot') < at('launch')
    for name in ['command', 'applied', 'stepped']:
        assert len(probes[name]) == int(bool(li))
    assert len(probes['network']) == 1 + int(bool(li))
    assert at('network') < at('boot') and probes['network'][0][1] == 1
    applied = at('applied') if li else None
    jump = (-1 if li == 1 else 1) << 64
    if li:
        assert at('boot') < at('command') < applied == at('stepped')
        assert probes['command'][0][1:] == (3644697600 - int(li == 2), jump & MASK96)
        assert probes['applied'][0][2] == jump & MASK96
        assert applied - at('command') == 90
        assert probes['network'][1] == (applied + 130, 2)
        assert applied < at('take')
    shifted = bool(li) and at('sample') <= applied < at('capture')
    cancel = bool(li) and applied >= at('capture')
    target = list(range(int(cancel), 2))
    assert [r.orig_ts for r in replies] == [step_mii.FIRST + i for i in target], 'reply set'
    assert len(probes['t3']) == len(events['commit_ntp']) == len(target)
    assert len(events['save']) == (0 if li else 2)
    assert len(events['consume']) == 0
    assert len(events['abort']) == len(events['rewind']) == 0
    for i in (0, 1):
        sample, old_tag, fast_at_sample = probes['sample'][i]
        capture, new_tag, fast_at_capture, stamp = probes['capture'][i]
        assert events['rx_sfd'][i] == sample == at('launch', i) + 20
        assert at('ingress', i) == sample + 40 and at('push', i) == sample + 80
        # The first fast edge strictly after the FIFO write captures the pointer.
        next_fast = 10 - (at('push', i) - 5) % 10
        assert at('pop', i) == at('push', i) + next_fast + 20
        assert capture == at('pop', i) + 10 == events['capture'][i]
        assert old_tag == 1 + int(bool(li) and applied < sample)
        assert new_tag == 1 + int(bool(li) and applied < capture)
        # When clocks coincide, the wires sampled at that edge precede its update.
        advances = (capture - sample) // 10
        continuous = (fast_at_sample + advances * INCR) & MASK96
        delta = jump if old_tag != new_tag else 0
        assert fast_at_capture == (continuous + delta) & MASK96, stem
        t2 = ((fast_at_capture >> 32) - BIAS) & MASK64
        assert stamp == (new_tag << 64) | t2, 'bias or generation'
        give, queued = probes['give'][i]
        assert capture < give < at('take', i) and queued == stamp
        mismatch = int(i == 0 and cancel)
        assert probes['take'][i][1:] == (t2, new_tag, 1 + int(bool(li)), mismatch), 'metadata'
        assert probes['decision'][i][1:] == (mismatch, int(not li), 16 if li else 2)
        if i not in target:
            continue
        j = target.index(i)
        reply = replies[j]
        assert (reply.li, reply.stratum) == ((3, 16) if li else (0, 2)), 'wire status'
        assert reply.recv_ts == t2
        assert probes['t3'][j][1:] == (new_tag, reply.xmit_ts)
        assert 9 < step_mii.delta(reply) * 1e6 / 2**32 < 19

    result = ('control' if not li else 'drop' if cancel else 'shift' if shifted else 'prior')
    sample, old_tag, _ = probes['sample'][0]
    capture, new_tag, fast, stamp = probes['capture'][0]
    t2 = stamp & MASK64
    uninterrupted = ((((fast - (jump if shifted else 0)) & MASK96) >> 32) - BIAS) & MASK64
    error = ((t2 - uninterrupted + (1 << 63)) & MASK64) - (1 << 63)
    assert error == (jump >> 32 if shifted else 0)
    return dict(phase=phase, ip=ip, signed=int(signed), li=li, ticks=ticks, action=result,
                command=at('command') if li else None, applied=applied,
                launch=at('launch'), sample=sample, ingress=at('ingress'), push=at('push'),
                pop=at('pop'), capture=capture, latency_ns=capture - sample,
                network=at('network', 1) if li else None, take=at('take'),
                old_tag=old_tag, new_tag=new_tag, t2=t2, error_ticks=error,
                delta_ticks=None if cancel else step_mii.delta(replies[0]),
                first_li=None if cancel else replies[0].li,
                next_li=replies[-1].li, next_stratum=replies[-1].stratum)


def jobs(phase):
    if phase in (2, 25):
        for ip in (4, 6):
            for signed in (False, True):
                yield ip, signed, 0, 5150
                for li in (1, 2):
                    for ticks in (5146, 5150, 5154, 5158, 5162):
                        yield ip, signed, li, ticks
    else:
        yield 4, False, 0, 5150


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    if not __debug__:
        parser.error('enable Python assertions')
    writer = None
    args.work.mkdir(exist_ok=True, parents=True)
    top = args.work.resolve() / 'input.v'
    top.write_bytes(args.top.read_bytes())
    for phase in (2, 25, 1, 3, 4, 6, 7, 8, 9, 10):
        work = args.work.resolve() / f'phase-{phase}'
        build(top, work, phase)
        for ip, signed, li, ticks in jobs(phase):
            step_mii.stimulus(work / 'mii.hex', ip, signed)
            row = simulate(work, phase, ip, signed, li, ticks)
            if writer is None:
                writer = csv.DictWriter(sys.stdout, fieldnames=row, lineterminator='\n')
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
