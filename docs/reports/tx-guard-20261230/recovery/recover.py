#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""MII service at an LI boundary, with stale then current four-source samples."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import io
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / 'tools/mixed/check_arty_channels.py').is_file())
REPORTS = ROOT / 'docs/reports'
EARLY = REPORTS / 'clock-step-20261230'
TX = REPORTS / 'discipline-20261230/txsfd'
X = REPORTS / 'xleave-20261230'
sys.path[:0] = [str(ROOT), str(TX)]
import sweep
from sweep import replay, score, step_mii
from tools.mixed.check_arty_channels import TB
Q = 1 << 32


def build(work, top):
    work.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text().split('    feed("mii.hex");')[0].rsplit('  initial begin', 1)[0]
    tb += (HERE / 'recovery.svh').read_text()
    (work / 'tb.sv').write_text(tb)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', '-DSERVO_EPOCH',
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe',
                    '-s', 'path_events', '-s', 'x02_watch', '-s', 'tx_track',
                    '-o', 'sim', top, 'tb.sv', step_mii.LEAP, EARLY / 'step_mii.sv',
                    X / 'watch.sv', TX / 'tx.sv'], cwd=work, check=True, timeout=60)


def request(work, ip, signed, n, cookie):
    src, dst = replay.addresses(ip, int(n == 4))
    key = (2 if n == 4 else 1) if signed else 0
    port = 20500 + n
    rx = 0x1122334455000000 + n if cookie else 0
    tx = 0x7766554433000000 + n
    out = io.StringIO()
    if n == 2:
        replay.packet(out, 4, *replay.HOSTS[4], 1,
                      replay.icmp.IcmpEcho(8, 456, n, bytes(i % 251 for i in range(1452))).build())
    body = replay.ntp.NtpPacket(poll=6, precision=-24, xmit_ts=tx, orig_ts=cookie, recv_ts=rx).build()
    datagram = replay.udp.UdpDatagram(port, 123, body + replay.signature(body, key)).build(src, dst)
    replay.packet(out, ip, src, dst, 17, datagram)
    (work / 'batch.hex').write_text(out.getvalue())
    return src, dst, port, key, tx, rx


def simulate(work, ip, signed, vote, withdraw, release):
    work.mkdir(parents=True, exist_ok=True)
    cmd = ['timeout', '90s', 'vvp', work.parent / 'sim', f'+li={vote}', '+ticks=2030000']
    if withdraw:
        cmd.append('+withdraw')
    if release:
        # Put the end of the calendar guard inside the third request.
        lead = {(4, False): 14100, (4, True): 14460, (6, False): 14420, (6, True): 14790}
        cmd.append(f'+lead={lead[ip, signed]}')
    path = work / f'{ip}-{int(signed)}-{vote}-{int(withdraw)}.log'
    lines = []
    requests = {}
    with path.open('w') as log, subprocess.Popen(cmd, cwd=work, stdin=subprocess.PIPE,
                                                 stdout=subprocess.PIPE, text=True) as proc:
        try:
            for raw in proc.stdout:
                log.write(raw)
                line = raw.rstrip()
                lines.append(line)
                if line.startswith(('FATAL:', 'ERROR:')):
                    raise RuntimeError(f'{path.name}: {line}')
                if line.startswith('NEXT '):
                    idx = int(line.split()[1])
                    ref = {2: 1, 5: 1, 6: 5, 7: 1, 8: 7}.get(idx)
                    cookie = 0
                    if ref:
                        seq = {p.dport - 20500: p for _, _, p in sweep.sent(lines)}
                        cookie = seq[ref].times[1]
                        assert cookie
                    requests[idx] = request(work, ip, signed, idx, cookie)
                    print(idx, file=proc.stdin, flush=True)
            assert proc.wait() == 0
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.terminate()
                proc.stdout.read()
    return lines, requests


def trials():
    for ip in (4, 6):
        for signed in (False, True):
            for vote, withdraw in [(0, False), (1, False), (2, False), (1, True), (2, True)]:
                yield ip, signed, vote, withdraw


def inspect(lines, requests, ip, signed, vote, withdraw, before, release):
    stats = score.verify(lines)
    trace = score._events(lines)
    step = bool(vote) and not withdraw
    inhibit = not before
    reverse = step and vote == 1
    suppressed = {2, 3} if inhibit else set()
    history = {8: 7}
    if not inhibit:
        history[2] = 1
    elif not step:
        history[5] = 1
    if not reverse:
        history[6] = 5
    hits = set(history)
    order = [n for n in range(1, 9) if n not in suppressed]
    replies = list(sweep.sent(lines))
    assert [p.dport - 20500 for _, _, p in replies] == order
    assert (stats['server'], stats['hits'], stats['rewinds']) == (len(order), len(hits), 0)
    assert stats['saves'] == len(order) - int(step) - 2*int(reverse)
    assert [r[4] - 20500 for r in trace['DEC']] == list(range(1, 9))
    assert [r[4] - 20500 for r in trace['DEC'] if r[-1] & 48] == order
    assert [r[4] - 20500 for r in trace['DEC'] if r[-1] & 8] == sorted(hits)
    assert trace['DEC'][1][-1] & 4  # The old cookie was confirmed at decision time.

    def rows(prefix):
        return [s[len(prefix):].split() for s in lines if s.startswith(prefix)]

    def event(kind):
        return [int(t) for t, name, *_ in rows('EV ') if name == kind]

    guard = [(int(t), int(gated)) for t, gated in rows('GUARD ')]
    assert guard == [(r[0], int(n in suppressed and not (n == 3 and release)))
                     for n, r in enumerate(trace['DEC'], 1)]
    assert [r[-1] & 1 for r in trace['DEC']] == [int(n in suppressed) for n in range(1, 9)]
    extension = []
    if release:
        take = [(int(t), int(active)) for t, active in rows('ADMIT ')]
        assert take == [(t, int(n in suppressed)) for n, t in enumerate(event('take'), 1)]
        (reopened,) = [int(t) for t, in rows('OPEN ')]
        assert take[2][0] < reopened < guard[2][0]
        extension = [take[2][0], reopened, take[2][1], guard[2][1], trace['DEC'][2][-1] & 1]
    (counts,) = rows('COUNTS ')
    assert list(map(int, counts)) == [int(step), int(step), 32*int(step), int(withdraw)]
    times = {int(i): int(t) for i, t in rows('NEXT ')}
    assert list(times) == list(range(1, 9))
    assert len(rows('WITHDRAW ')) == int(withdraw)
    if withdraw:
        assert times[2] < int(rows('WITHDRAW ')[0][0]) < trace['DEC'][1][0]

    echo = []
    actual = {}
    outputs = {}
    launches = list(score._wire(trace['TX'], True))
    sfds = rows('SFD ')
    assert len(launches) == len(sfds)
    for i, (sfd, end, frame) in enumerate(launches):
        t, acc, epoch = sfds[i]
        assert int(t) == sfd
        actual[sfd] = (int(acc, 16) >> 32, int(epoch, 16), trace['CAP'][i][-1])
        if frame[12:14] == bytes.fromhex('0800') and frame[23] == 1:
            header = replay.ipv4.IPv4Packet.parse(frame[14:-4])
            assert (header.dst, header.src) == replay.HOSTS[4]
            assert header.payload == replay.icmp.IcmpEcho(0, 456, 2, bytes(i % 251 for i in range(1452))).build()
            echo.append((sfd, end))
    ((echo_sfd, echo_end),) = echo
    epochs = event('epoch')
    locks = [int(t) for t, in rows('LOCK ')]
    assert len(locks) == len(epochs) == 1 + int(step)
    assert epochs[0] < locks[0] < times[1]
    samples = [(int(t), int(epoch), int(peer)) for t, epoch, peer in rows('SAMPLE ')]
    assert len(samples) == 32 * int(step)
    assert len(rows('UPDATE ')) == len(event('step')) == len(rows('APPLY ')) == int(step)
    at = net = correction = relock = ''
    if step:
        (at,) = event('step')
        [(t, amount)] = rows('APPLY ')
        assert int(t) == at and int(amount, 16) == ((-1 if reverse else 1) << 64) % (1 << 96)
        assert trace['DEC'][2][0] < at < echo_end and echo_sfd < at
        net = epochs[1]
        assert at < net < times[4]
        assert [(g, peer) for _, g, peer in samples] == [
            (g, k % 4) for g in (1, 2) for k in range(16)]
        [(update, generation, offset)] = rows('UPDATE ')
        assert int(generation) == 2 and int(offset, 16) == 0
        correction, relock = int(update), locks[1]
        assert times[4] < samples[0][0] < samples[-1][0] < correction < relock < times[5]
        if before:
            assert event('commit_ntp')[2] < at < replies[1][0]
    stamps = {}
    classic_delta = ''
    for n, (sfd, end, packet) in zip(order, replies):
        src, dst, port, key, tx, rx = requests[n]
        assert (packet.v6, packet.src, packet.dst, packet.dport) == (
            int(ip == 6), int.from_bytes(dst, 'big'), int.from_bytes(src, 'big'), port)
        assert packet.body[48:] == replay.signature(packet.body[:48], key)
        li = vote if n == 1 or (n < 4 and step) else 0
        if n == 4 and step:
            li = 3
            assert end < samples[0][0]
        assert (packet.body[0], packet.body[1]) == ((li << 6) | 0x24, 16 if li == 3 else 2)
        origin, receive, transmit = packet.times
        assert origin == (rx if n in hits else tx)
        assert receive and transmit
        observed, epoch, stamps[n] = actual[sfd]
        outputs[n] = sfd
        if n == 1:
            target = 3644697600 - int(vote == 2)
            assert Q // 50 < (target << 32) - observed < Q * 21 // 1000
        assert epoch == 1 + int(step and n > 1)
        assert abs(sweep.delta(stamps[n], observed)) <= 1
        if n in hits:
            assert transmit == stamps[history[n]]
        else:
            assert 0 < sweep.delta(transmit, receive) < Q // 1000
            delta = sweep.delta(transmit, observed)
            if n == 3:
                classic_delta = delta
            shift = (Q if reverse else -Q) if n == 3 and step else 0
            assert abs(delta - shift) < Q // 1000
    return [ip, int(signed), vote, int(withdraw), trace['DEC'][1][0], trace['DEC'][2][0],
            at, net, outputs.get(2, ''), outputs.get(3, ''), classic_delta, outputs[4],
            len(samples), correction, relock, outputs[5], int(5 in hits), int(6 in hits), outputs[8],
            stats['server'], stats['hits'], stats['saves']] + extension


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--before', action='store_true', help='expect pre-fix stale replies')
    mode.add_argument('--release', action='store_true', help='guard clears after metadata, before decision')
    parser.add_argument('--jobs', type=int, default=1)
    args = parser.parse_args()
    work = args.work.resolve()
    build(work, args.rtl.resolve())
    writer = csv.writer(sys.stdout, lineterminator='\n')
    columns = ('ip signed li withdrawn decision2_ns decision3_ns step_ns epoch_ns '
               'sfd2_ns sfd3_ns t3_minus_sfd3_q32 sfd4_ns samples update_ns lock_ns '
               'sfd5_ns hit5 hit6 hit8_sfd_ns replies hits saves').split()
    if args.release:
        columns += 'take3_ns reopen_ns take3_guard decision3_guard decision3_stale'.split()
    writer.writerow(columns)

    def run(trial):
        folder = work / '-'.join(str(int(v)) for v in trial)
        lines, requests = simulate(folder, *trial, args.release)
        return inspect(lines, requests, *trial, args.before, args.release)

    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        cases = (trial for trial in trials() if not args.release or trial[2] == 0)
        for row in workers.map(run, cases):
            writer.writerow(row)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
