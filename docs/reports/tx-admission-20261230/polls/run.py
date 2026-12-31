#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay the signed-poll workloads on the split compact profile."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
REPORTS = HERE.parents[1]
OLD = REPORTS/'tx-latency-20261230'
sys.path[:0] = [str(OLD/'authpoll'), str(OLD/'up')]
import authpoll
import collision
from authpoll import unique
from collision import BOARD, CLIENT, NONCE, PORT, ROUTER, TB, arp, eth, icmpv6, ntp, replay, send, udp
from tools.golden import ipv6

PEER = ipv6.addr('fe80::99')
LOCAL = replay.HOSTS[6][1]


@dataclass(frozen=True)
class Case:
    upstream: int
    phase: int
    first: str
    scenario: str
    echo: int
    countdown: int
    second: str = ''
    gap: int = 0

    @property
    def profile(self):
        return f'v{self.upstream}-{self.phase}'

    @property
    def name(self):
        return f'{self.profile}-{self.scenario}-{self.first}-{self.second or "none"}-{self.echo}-{self.gap}'


def cases():
    # Keep precisely the historical stimuli, including the two extra RX
    # cycles of the 'edge' cases. Results are recomputed from actual grants.
    for family, name in [(4, 'results.csv'), (6, 'results6.csv')]:
        with (OLD/'authpoll'/name).open() as stream:
            for row in csv.DictReader(stream):
                yield Case(family, int(row['phase']), row['mode'], row['case'],
                           int(row['echo']), int(row['countdown']))
    for name in ('results.csv', 'shifted.csv'):
        with (OLD/'authfollow'/name).open() as stream:
            for row in csv.DictReader(stream):
                echo = int(row['echo'])
                yield Case(6, int(row['phase']), 's6', 'follow', echo, 1500+12304*echo,
                           row['second'], int(row['extra_nibbles']))


def advertisement():
    na = icmpv6.NeighborAdvertisement(PEER, options=[(icmpv6.OPT_TLLA, CLIENT)])
    return ipv6.IPv6Packet(PEER, LOCAL, 58, na.build(PEER, LOCAL), hop_limit=255).build()


def build(folder, source, case):
    folder.mkdir(parents=True, exist_ok=True)
    family = case.upstream
    if family == 6:
        source = authpoll.ipv6.address(source, unique)
    rtl = folder/'instrumented.v'
    rtl.write_text(source)
    print(case.profile, sha256(source.encode()).hexdigest(), file=sys.stderr)
    # The source bootstraps polling time once before the burst. Monitoring
    # thereafter is passive. Extend the post-burst observation for two replies.
    tb, _ = TB.read_text().split('  initial begin\n    repeat (12)')
    tb = unique(tb, 'initial begin #8; forever #20 tx', f'initial begin #{case.phase}; forever #20 tx')
    monitor = (OLD/'up/collision.svh').read_text()
    monitor, _ = monitor.split('  reg [15:0] queued_q;')
    monitor = unique(monitor, '3800 : 950', '4600 : 1700')
    if 'input track,' in source:
        monitor += (HERE/'admission.svh').read_text()
    monitor += (HERE/'observe.svh').read_text().replace('UPSTREAM', str(family))
    for name, template in [('tb.sv', tb+monitor), ('watch.sv', (collision.X/'watch.sv').read_text()),
                           ('leap.sv', replay.LEAP.read_text())]:
        (folder/name).write_text(template.replace('dut.tsfd', 'dut.mii_tx.o_sfd'))
    subprocess.run(['iverilog', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(rtl),
                    '-DCHECK_METADATA', '-s', 'arty_channels_tb', '-s', 'observe', '-s', 'x02_watch',
                    '-o', 'sim', rtl, 'tb.sv', 'leap.sv', 'watch.sv'], cwd=folder, check=True, timeout=60)


def simulate(root, case):
    work = root/case.name
    work.mkdir(parents=True, exist_ok=True)
    with (work/'gateway.hex').open('w') as stream:
        if case.upstream == 6:
            send(stream, eth.ETHERTYPE_IPV6, advertisement())
        else:
            reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
            send(stream, eth.ETHERTYPE_ARP, reply.build())
    collision.stimulus(work, int(case.first[1]), int(case.first[0]=='s'), case.echo)
    if case.second:
        family = int(case.second[1])
        src, dst = replay.HOSTS[family]
        header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=NONCE+1).build()
        body = header+replay.signature(header, int(case.second[0]=='s'))
        with (work/'request.hex').open('a') as out:
            out.write('00\n'*case.gap)
            replay.packet(out, family, src, dst, 17, udp.UdpDatagram(PORT+1, 123, body).build(src, dst))
    sim = root/case.profile/'sim'
    args = ['vvp', '-n', sim, '+li=0', '+ticks=4000000', f'+countdown={case.countdown}']
    if case.echo:
        args.append('+echo')
    if case.scenario == 'edge':
        args.append('+edge')
    with (work/'trace.log').open('w') as log:
        subprocess.run(args, cwd=work, check=True, timeout=90, stdout=log, stderr=subprocess.STDOUT)
    return case.name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('rtl', type=Path)
    parser.add_argument('donor', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--jobs', choices=(1, 2), type=int, default=1)
    args = parser.parse_args()
    if not __debug__:
        parser.error('enable Python assertions')
    root = args.work.resolve()
    runs = list(cases())
    assert len({c.name for c in runs}) == len(runs) == 100
    source = authpoll.instrument(args.rtl.read_text(), args.donor.read_text())
    for case in {c.profile:c for c in runs}.values():
        build(root/case.profile, source, case)
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for i, name in enumerate(pool.map(lambda c: simulate(root, c), runs), 1):
            print(i, name, flush=True)


if __name__ == '__main__':
    main()
