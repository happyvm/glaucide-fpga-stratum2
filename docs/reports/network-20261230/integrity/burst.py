#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Interleave integrity failures with successes through two TX ring turns."""
import argparse
import csv
from pathlib import Path
import sys
import check


def stimulus():
    stream = []

    def put(kind, fault, bit):
        stream.append(check.make(kind, fault, bit, len(stream)+1))

    for turn in range(4):
        # Every valid request is uniquely identifiable, including ARP and NS.
        for i, kind in enumerate(check.TYPES):
            fault = ('fcs', 'phy', 'udp' if i < 4 else 'icmp' if kind != 'arp' else 'fcs',
                     'ip' if kind in ('e4', 'n4', 's4') else 'fcs')[turn]
            put(kind, fault, i % 4 if fault == 'phy' else 2*i)
            put(check.TYPES[(i+turn+1) % len(check.TYPES)], 'clean', (i+turn) % 4)
    for i in range(112):
        kind = 'e4' if i % 2 == 0 else 'e6'
        fault = ('fcs', 'phy', 'icmp')[i//7 % 3] if i % 7 == 0 else 'clean'
        put(kind, fault, i % 4)
    assert len(stream) == 176 and sum(req.accepted for req in stream) == 128
    return stream


def order(lines):
    # Extract the response IDs before comparing all fields and payloads.
    # This permits a scheduling change without masking a duplicate or omission.
    _, *packets = check.frames(lines)
    seen = []
    for frame in packets:
        if frame.ethertype == check.eth.ETHERTYPE_ARP:
            ident = frame.payload[27] - 100
        else:
            ipv4 = frame.ethertype == check.eth.ETHERTYPE_IPV4
            ip = (check.ipv4.IPv4Packet if ipv4 else check.ipv6.IPv6Packet).parse(frame.payload)
            proto = ip.proto if ipv4 else ip.next_header
            if proto == 17:
                ident = int.from_bytes(ip.payload[32:40], 'big') - check.ORIGIN
            elif proto == 58 and ip.payload[0] == 136:
                ident = ip.dst[-1] - 100
            else:
                ident = int.from_bytes(ip.payload[6:8], 'big')
        seen.append(ident)
    return seen


def main():
    if not __debug__:
        raise SystemExit('Python assertions required')
    arg = argparse.ArgumentParser(description=__doc__)
    arg.add_argument('top', type=Path)
    arg.add_argument('work', type=Path)
    arg.add_argument('--phase', type=int, default=8, choices=range(40))
    arg.add_argument('--recheck', action='store_true')
    args = arg.parse_args()
    folder = args.work.resolve()
    requests = stimulus()
    folder.mkdir(parents=True, exist_ok=True)
    if not args.recheck:
        check.build(args.top.resolve(), folder, args.phase)
        check.simulate(folder, 'burst', requests)
    lines = (folder/'burst/run.log').read_text().splitlines()
    ids = order(lines)
    row = check.verify(lines, requests, args.phase, order=ids)
    output = csv.writer(sys.stdout, lineterminator='\n')
    output.writerow('phase_ns case rx terminal_err rejected replies rx_credits tx_grants rewinds commits'.split())
    output.writerow([args.phase, 'burst', *row])


if __name__ == '__main__':
    main()
