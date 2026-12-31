#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Four mixed MII requests at minimum gap, changing the client port at each wave."""
import argparse
import csv
import io
from pathlib import Path
import subprocess
import sys

from replay import HOSTS, build, packet, signature
from score import verify
from tools.golden import ntp, udp
from tools.mixed.check_arty_channels import unicast

# Two distinct test keys, to keep all four associations independent.
KINDS = ((4, 0), (6, 1024), (6, 0), (4, 1))


def issue(folder, n, order, cookies):
    queue = io.StringIO()
    requests = {}
    for index in order:
        family, key = KINDS[index]
        src, dst = HOSTS[family]
        cookie = cookies[index]
        port = 20200 + 4 * n + index
        tx = 0x3000000000000000 + port
        rx = 0x5000000000000000 + port if cookie else 0
        body = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=tx, orig_ts=cookie, recv_ts=rx).build()
        segment = udp.UdpDatagram(port, 123, body + signature(body, key)).build(src, dst)
        packet(queue, family, src, dst, 17, segment)
        requests[port] = index, rx, tx
    (folder / 'batch.hex').write_text(queue.getvalue())
    return requests


def decode(lines, requests, historical):
    trace = [(int(line.split()[1]), int(line.split()[2], 16))
             for line in lines if line.startswith('TX ')]
    cookies = [0] * 4
    for family, ip in unicast(trace):
        assert (ip.dst, ip.src) == HOSTS[family]
        assert (ip.proto if family == 4 else ip.next_header) == 17
        assert ip.payload[6:8] != bytes(2)
        pkt = udp.UdpDatagram.parse(ip.src, ip.dst, ip.payload)
        assert pkt.sport == 123
        index, rx, tx = requests.pop(pkt.dport)
        version, key = KINDS[index]
        assert family == version
        reply = ntp.NtpPacket.parse(pkt.payload)
        assert (reply.mode, reply.vn, reply.li, reply.stratum) == (4, 4, 0, 2)
        assert reply.extensions == signature(pkt.payload[:48], key)
        assert reply.orig_ts == (rx if historical else tx), (index, historical, reply.orig_ts)
        cookies[index] = reply.recv_ts
    assert not requests and all(cookies) and len(set(cookies)) == 4, requests
    return cookies


def run(folder, order):
    batches = [[0] * 4]
    lines = []
    cursor = 0
    # First exchange, consume first, replay consumed first, consume third.
    source = (0, 1, 1, 3)
    cmd = ['timeout', '120s', 'vvp', 'sim', '+li=0']
    path = folder / ('mixed-' + ''.join(map(str, order)) + '.log')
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
                if n > 1:
                    batches.append(decode(lines[cursor:], requests, n in (3, 5)))
                assert n == len(batches)
                if n <= 4:
                    cursor = len(lines)
                    sequence = order if n % 2 else order[::-1]
                    requests = issue(folder, n, sequence, batches[source[n-1]])
                    print(n, file=proc.stdin, flush=True)
            assert proc.wait() == 0 and len(batches) == 5
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
            path.write_text('\n'.join(lines) + '\n')
    stats = verify(lines)
    assert stats['server'] == 16 and stats['hits'] == 8
    assert stats['client'] == 0 and stats['control'] == 1
    return stats


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--phase', action='append', type=int, choices=range(1, 20))
    args = parser.parse_args()
    if not __debug__:
        parser.error('Python assertions must be enabled')
    writer = None
    for phase in args.phase or (8, 13):
        folder = args.work / str(phase)
        folder.mkdir(exist_ok=True, parents=True)
        build(folder, args.top.resolve(), phase)
        for order in [(0, 1, 2, 3), (3, 0, 1, 2), (2, 3, 0, 1), (1, 2, 3, 0)]:
            row = dict(phase=phase, order=''.join(map(str, order)), **run(folder, order))
            if writer is None:
                writer = csv.DictWriter(sys.stdout, row, lineterminator='\n')
                writer.writeheader()
            writer.writerow(row)
            sys.stdout.flush()


if __name__ == '__main__':
    main()
