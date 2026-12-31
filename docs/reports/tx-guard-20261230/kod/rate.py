#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check normal replies, KoD RATE and recovery across a month-end with LI=0."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = next(parent for parent in HERE.parents if (parent / 'tools/mixed/check_arty_channels.py').is_file())
REPORTS = ROOT / 'docs/reports'
X = REPORTS / 'xleave-20261230'
sys.path[:0] = [str(ROOT), str(REPORTS / 'discipline-20261230/txsfd')]
from sweep import replay, score, sent
from tools.mixed.check_arty_channels import TB

COUNT = 16
PORT = 20700
NONCE = 0x7755331100000000
MIDNIGHT = 3644697600
Q = 1 << 32


def build(work, top):
    work.mkdir(parents=True, exist_ok=True)
    tb = TB.read_text().split('    feed("mii.hex");')[0] + (HERE / 'rate.svh').read_text()
    (work / 'tb.sv').write_text(tb)
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', '-DSERVO_EPOCH',
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe',
                    '-s', 'x02_watch', '-o', 'sim', top, 'tb.sv', replay.LEAP, X / 'watch.sv'],
                   cwd=work, check=True, timeout=60)


def batch(path, ip, signed, start):
    src, dst = replay.HOSTS[ip]
    with path.open('w') as stream:
        for i in range(start, start + COUNT):
            body = replay.ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+i).build()
            signed_body = body + replay.signature(body, int(signed))
            packet = replay.udp.UdpDatagram(PORT+i, 123, signed_body).build(src, dst)
            replay.packet(stream, ip, src, dst, 17, packet)


def simulate(work, ip, signed, guard):
    folder = work / f'{ip}-{int(signed)}-{int(guard)}'
    folder.mkdir(exist_ok=True)
    batch(folder / 'batch.hex', ip, signed, 1)
    args = ['vvp', work / 'sim', '+li=0']
    if guard:
        args += ['+ticks=35000', '+guarded']
        batch(folder / 'next.hex', ip, signed, COUNT+1)
    else:
        args += ['+ticks=3000000']
    with (folder / 'run.log').open('w') as f:
        subprocess.run(args, cwd=folder, stdout=f, stderr=subprocess.STDOUT, check=True, timeout=90)
    return (folder / 'run.log').read_text().splitlines()


def trials():
    for ip in (4, 6):
        for signed in (False, True):
            for guard in (False, True):
                yield ip, signed, guard


def inspect(lines, ip, signed, guard):
    stats = score.verify(lines)
    trace = score._events(lines)
    replies = list(sent(lines))
    assert len(trace['EPOCH']) == 1
    assert not any(line.endswith((' step', ' unsync')) for line in lines if line.startswith('EV '))
    assert stats['hits'] == stats['rewinds'] == stats['client'] == 0
    assert stats['server'] == len(replies) == COUNT
    assert not trace['CANCEL']
    first = COUNT + 1 if guard else 1
    assert [p.dport for _, _, p in replies] == list(range(PORT+first, PORT+first+COUNT))
    packets = {p.dport-PORT: (sfd, p) for sfd, _, p in replies}
    rates = [line.split()[1:] for line in lines if line.startswith('RATE ')]
    assert len(rates) == len(trace['DEC']) == COUNT * (1 + int(guard))
    midnight = [int(line.split()[1]) for line in lines if line.startswith('MIDNIGHT ')]
    assert len(midnight) == int(guard)
    if guard:
        assert trace['DEC'][COUNT-1][0] < midnight[0] < trace['DEC'][COUNT][0]
        assert replies[0][0] > midnight[0]
    src, dst = (int.from_bytes(address, 'big') for address in replay.HOSTS[ip])
    saves = 0
    for start, phase in [(0, 'guard'), (COUNT, 'post')] if guard else [(0, 'control')]:
        blocked = phase == 'guard'
        normal, kod, leaked = 0, 0, 0
        offsets, sfds = [], []
        for j in range(COUNT):
            n = start + j + 1
            t, *data = rates[n-1]
            now, count, new, allowed, leak, status = (int(item, 16) for item in data)
            assert (count, new, allowed) == (min(j, 8), min(j+1, 8), int(j < 8))
            assert not (allowed and leak)
            assert status == (0x22 if blocked else 2)
            offset = ((now - MIDNIGHT*Q) * 10**9) // Q
            lower, upper = {'control': (-30_000_000, -29_000_000), 'guard': (-1_000_000, 0),
                            'post': (0, 1_000_000)}[phase]
            assert lower < offset < upper
            offsets.append(offset)
            decision = trace['DEC'][n-1]
            assert decision[:5] == (int(t), int(ip == 6), src, dst, PORT+n)
            assert decision[6:10] == (0, 0, NONCE+n, int(signed))
            leaked += leak
            rate = not allowed and not leak
            assert decision[-1] == (1 if blocked else 16 if rate else 32)
            if blocked:
                assert n not in packets
                continue
            sfd, p = packets[n]
            sfds.append(sfd)
            assert (p.v6, p.src, p.dst, p.sport, p.dport) == (int(ip == 6), dst, src, 123, PORT+n)
            assert p.body[48:] == replay.signature(p.body[:48], int(signed))
            assert p.body[2:4] == bytes([6, 232])  # poll 6, precision -24
            if rate:
                assert p.body[:2] == bytes([0xe4, 0])
                assert p.body[12:24] == b'RATE' + bytes(8)
                assert p.times == (NONCE+n,) * 3
                kod += 1
            else:
                assert p.body[:2] == bytes([0x24, 2]) and p.body[12:16] != b'RATE'
                origin, rx, tx = p.times
                assert (origin, rx) == (NONCE+n, decision[5]) and 0 < tx-rx < Q//1000
                normal += 1
        assert offsets == sorted(offsets)
        assert normal == (0 if blocked else 8+leaked)
        assert kod == (0 if blocked else COUNT-8-leaked)
        assert leaked < COUNT-8  # Every batch includes at least one RATE candidate.
        saves += normal
        yield [ip, int(signed), phase, COUNT, offsets[0], offsets[-1], 8, leaked,
               COUNT-8-leaked, normal, kod, COUNT-normal-kod, sfds[0] if sfds else '',
               sfds[-1] if sfds else '']
    assert stats['saves'] == saves


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--jobs', choices=(1, 2), type=int, default=1)
    args = parser.parse_args()
    work = args.work.resolve()
    build(work, args.rtl.resolve())

    def run(trial):
        return list(inspect(simulate(work, *trial), *trial))

    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('ip signed phase requests first_offset_ns last_offset_ns within_limit '
                    'leak_candidates rate_candidates normal kod silent first_sfd_ns last_sfd_ns'.split())
    with ThreadPoolExecutor(max_workers=args.jobs) as workers:
        for rows in workers.map(run, trials()):
            writer.writerows(rows)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
