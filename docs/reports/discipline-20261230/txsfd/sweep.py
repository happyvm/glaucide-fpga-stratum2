#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Timing of leap steps at T3, commit, TX SFD and stamp capture in the split top."""
import argparse
import csv
import io
from pathlib import Path
import subprocess
import sys

from tools.mixed.check_arty_channels import TB
HERE = Path(__file__).resolve().parent
REPORTS = TB.parents[3] / 'docs/reports'
EARLY = REPORTS / 'clock-step-20261230'
X = REPORTS / 'xleave-20261230'
sys.path[:0] = [str(X), str(EARLY)]
import score
import replay
import step_mii

Q = 1 << 32
MASK = (1 << 64) - 1


def build(work, top):
    work.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text().split('    feed("mii.hex");')[0] + (HERE / 'drive.svh').read_text()
    (work / 'tb.sv').write_text(tb)
    subprocess.run(['iverilog', '-g2012', '-DSERVO_EPOCH', '-DCHECK_METADATA',
                    '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'path_events',
                    '-s', 'x02_watch', '-s', 'tx_track', '-o', 'sim', top, 'tb.sv',
                    step_mii.LEAP, EARLY / 'step_mii.sv', X / 'watch.sv', HERE / 'tx.sv'],
                   cwd=work, check=True)


def request(work, ip, signed, n, cookie=0, load=False):
    item = replay.stimulus(work, ip, signed, 'chain', n, cookie)
    size = 0
    if load:
        src, dst = replay.HOSTS[4]
        data = bytes(i % 251 for i in range(1452))
        req = replay.icmp.IcmpEcho(8, 456, n, data).build()
        item[-1].append((4, replay.icmp.IcmpEcho(0, 456, n, data).build()))
        out = io.StringIO()
        replay.packet(out, 4, src, dst, 1, req)
        path = work / 'batch.hex'
        path.write_text(out.getvalue() + path.read_text())
        size = len(out.getvalue().splitlines())
    return item, size


def sent(lines):
    tx = [(int(t), int(value, 16)) for _, _, t, value in
          (l.split() for l in lines if l.startswith('X02 TX '))]
    for sfd, end, frame in score._wire(tx, True):
        packet = score._ntp(frame)
        if packet and packet.mode == 4:
            family = replay.ipv6.IPv6Packet if packet.v6 else replay.ipv4.IPv4Packet
            ip = family.parse(frame[14:-4])
            assert ip.payload[6:8] != bytes(2)
            datagram = replay.udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
            assert datagram.payload == packet.body
            yield sfd, end, packet


def run(work, ip, signed, vote, ticks, name, warm=False, recover=False, load=False):
    cmd = ['timeout', '55s', 'vvp', 'sim', f'+li={vote}', f'+ticks={ticks}']
    cmd += ['+' + flag for flag, b in [('warm', warm), ('recover', recover), ('load', load)] if b]
    path = work / f'{ip}-{int(signed)}-{vote}-{name}.log'
    req, _ = request(work, ip, signed, 1 if warm else 2, load=load)
    requests = [req]
    if warm:
        (work / 'batch.hex').rename(work / 'warm.hex')
    lines = []
    with path.open('w') as log, subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE,
                                                 stdout=subprocess.PIPE, text=True) as proc:
        try:
            for raw in proc.stdout:
                log.write(raw)
                line = raw.rstrip()
                lines.append(line)
                if line.startswith(('FATAL:', 'ERROR:')):
                    raise RuntimeError(line)
                if line.startswith('NEXT '):
                    idx = int(line.split()[1])
                    seq = list(sent(lines))
                    assert len(seq) == len(requests)
                    cookie = seq[-1][2].times[1]
                    req, _ = request(work, ip, signed, idx + 1, cookie)
                    requests.append(req)
                    print(idx, file=proc.stdin, flush=True)
            assert proc.wait() == 0
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
    return lines, requests


def trials(work):
    # Times in ns from no-step controls. Align leap commands to the real
    # 25 MHz clock. A preload of 5970 system ticks gives step at 60525 ns.
    timings = [(4, False, 60695, 60715, 61535, 62388),
               (4, True, 64715, 67235, 68155, 69028),
               (6, False, 62315, 62335, 63255, 64108),
               (6, True, 66335, 68855, 69875, 70748)]

    def ticks(at):
        return 5970 + 4*((at - 60525) // 40)

    for ip, signed, t3, end, commit, sfd in timings:
        yield (ip, signed, 0, 6700, 'control', False, False, False)
        _, size = request(work, ip, signed, 2, load=True)
        request(work, ip, signed, 1)
        warm = 40 * (1000 + len((work / 'batch.hex').read_text().splitlines()))
        for vote in (1, 2):
            for name, when in [('fence', t3-130), ('lag', t3-1), ('tail', t3+40),
                               ('saved', end+430), ('queued', commit+220), ('before', sfd-1),
                               ('between', sfd+40), ('late', sfd+90), ('after', sfd+130),
                               ('history', warm+commit+220), ('load', 40*size+t3+20000)]:
                recover = name in ('queued', 'tail', 'between', 'late')
                yield (ip, signed, vote, ticks(when), name, name == 'history', recover, name == 'load')


def delta(a, b):
    return ((a - b + (1 << 63)) & MASK) - (1 << 63)


def inspect(lines, requests, ip, signed, vote, ticks, name, warm, recover, load):
    stats = score.verify(lines)
    if load:
        symbols = [(int(t), int(value, 16)) for _, _, t, value in
                   (s.split() for s in lines if s.startswith('X02 TX '))]
        actual = []
        for _, _, frame in score._wire(symbols, True):
            if frame[12:14] == bytes.fromhex('0800') and frame[23] == 1:
                actual.append((4, replay.ipv4.IPv4Packet.parse(frame[14:-4]).payload))
        assert actual == requests[0][-1]
    replies = list(sent(lines))
    aborted = name == 'fence'
    assert stats['server'] == len(replies) == len(requests) - int(aborted)
    assert stats['rewinds'] == int(aborted) and stats['hits'] == int(warm or recover)

    def rows(prefix):
        return [s[len(prefix):].split() for s in lines if s.startswith(prefix)]

    def events(kind):
        return [int(t) for t, event, *_ in rows('EV ') if event == kind]

    step = events('step')
    assert len(step) == int(bool(vote))
    if step:
        (applied,) = rows('APPLY ')
        assert int(applied[0]) == step[0]
        assert int(applied[1], 16) == ((-1 if vote == 1 else 1) << 64) % (1 << 96)
    offset = int(warm)
    t3_at = events('t3')[offset]
    network = events('epoch')[-1] if vote else None
    start = [ip, int(signed), vote, name, ticks, step[0] if vote else '', network or '', t3_at]
    if aborted:
        assert not events('commit_ntp') and not events('save') and not rows('RECORD ')
        assert network <= t3_at
        return start + [''] * 9

    stamps = []
    for i, (sfd, _, packet) in enumerate(replies):
        src, dst, port, key, tx, rx, _ = requests[i]
        assert (packet.v6, packet.src, packet.dst, packet.dport) == (
            int(ip == 6), int.from_bytes(dst, 'big'), int.from_bytes(src, 'big'), port)
        assert packet.body[48:] == replay.signature(packet.body[:48], key)
        assert packet.body[1] == 2 and packet.body[0] >> 6 == (vote if i <= offset else 0)
        hit = (warm and i == 1) or (recover and i == 2)
        assert packet.times[0] == (rx if hit else tx)
        if hit:
            assert packet.times[2] == stamps[-1]
        j = [int(row[0]) for row in rows('SFD ')].index(sfd)
        stamp = int(rows('X02 CAP ')[j][-1], 16)
        stamps.append(stamp)
        record_at, record, _ = rows('RECORD ')[i]
        assert int(record, 16) == (packet.times[1] << 64) | stamp
        if i == offset:
            actual = int(rows('SFD ')[j][1], 16) >> 32
            at = int(rows('CAPTURE ')[j][0])
            assert sfd < at < int(record_at)
            commit = events('commit_ntp')[i]
            save = [t for t in events('save') if t3_at <= t <= commit]
            assert len(save) == int(not (signed and name in ('lag', 'tail')))
            assert t3_at < commit < sfd
            diff = delta(packet.times[2], actual)
            delay = delta(stamp, actual)
            correction = {0: 0, 1: -Q, 2: Q}[vote]
            assert abs(delay - (correction if vote and sfd < step[0] < at else 0)) <= 1
            if not hit:
                assert abs(diff + (correction if vote and step[0] < sfd else 0)) < Q // 1000
            result = start + [save[0] if save else '', commit, sfd, at, record_at, diff if not hit else '',
                              delay, int(hit), 'fallback_then_hit' if recover else '']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    args = parser.parse_args()
    work = args.work.resolve()
    build(work, args.rtl.resolve())
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('ip signed li scenario preload step_ns epoch_net_ns t3_ns save_ns commit_ns sfd_ns '
                    'capture_ns record_ns t3_minus_sfd_q32 stamp_minus_sfd_q32 history recovery'.split())
    for trial in trials(work):
        lines, requests = run(work, *trial)
        writer.writerow(inspect(lines, requests, *trial))
        sys.stdout.flush()


if __name__ == '__main__':
    main()
