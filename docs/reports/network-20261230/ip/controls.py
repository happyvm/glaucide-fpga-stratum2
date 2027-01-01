#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative controls on saved traces only. Keep the RTL and inputs untouched."""
from pathlib import Path
import argparse
import check


def reject(f, *args):
    try:
        list(f(*args))
    except AssertionError:
        return
    raise AssertionError('mutated trace accepted')


def controls(work, icmp4_errors=False):
    count = 0
    for name, cases in check.scenarios(icmp4_errors):
        events = check.score._events((work/f'{name}.log').read_text().splitlines())
        list(check.inspect(name, cases, events))
        for index, case in enumerate(cases):
            if case.role != 'probe':
                continue
            original = events['IP'][index]
            # Toggle the UDP admission bit for each silent drop and vice versa.
            changed = list(original)
            changed[4] = 0 if changed[4] else 1
            events['IP'][index] = tuple(changed)
            reject(check.inspect, name, cases, events)
            events['IP'][index] = original
            count += 1
            if case.response == 'port':
                # Corrupt only the final quoted octet. Both outer checksums
                # remain valid, so the exact quote comparison must fail.
                wire = next(raw for _, _, raw in check.score._wire(events['TX'], True)
                            if raw[12:14] == b'\x86\xdd' and raw[20] == 58)
                body = wire[54:-5]+bytes([wire[-5] ^ 1])
                pseudo = check.csum.pseudo_header_v6(wire[22:38], wire[38:54], 58, len(body))
                checksum = check.csum.internet_checksum(pseudo+body[:2]+bytes(2)+body[4:])
                fixed = body[:2]+checksum.to_bytes(2, 'big')+body[4:]
                assert check.csum.upper_layer_ok(pseudo, fixed)
                mutated = check.csum.append_fcs(wire[:54]+fixed)
                assert check.csum.check_fcs(mutated)
                reject(check.reply, case, 6, mutated, 0, 0)
                count += 1
        # The final signed guard must be present on MII in every batch.
        events['TX'].pop(-2)
        reject(check.inspect, name, cases, events)
        count += 1
    assert count == 103
    print(f'{count} altered observations rejected')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('work', type=Path)
    parser.add_argument('--icmp4-errors', action='store_true')
    args = parser.parse_args()
    controls(args.work, args.icmp4_errors)
