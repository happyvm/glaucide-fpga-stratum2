#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all profiles against the lot 20 snapshot, including TxSchedule state."""
import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
LAT = re.compile(rb"^module arty_top_core_lat\(.*?^endmodule$", re.S | re.M)


def profiles(file):
    with file.open() as stream:
        return {r['profile']: r['sha256'] for r in csv.DictReader(stream)}


def checked(path, expected):
    top = path.read_bytes()
    if sha256(top).hexdigest() != expected:
        raise ValueError(f"unrecognised profile {path}")
    return top


def main(before, after):
    reference = profiles(HERE.parent / 'kod-policy-20261230/profiles.csv')
    current = profiles(HERE / 'profiles.csv')
    if reference.keys() != current.keys() or len(reference) != 5:
        raise ValueError('incomplete inventory')
    schedulers = set()
    for profile in reference:
        rel = Path(profile) / 'arty_top.v'
        a = checked(before / rel, reference[profile])
        b = checked(after / rel, current[profile])
        if profile in ('native', 'server'):
            if a != b:
                raise ValueError(f"{profile} changed")
            print(profile, 'unchanged')
            continue
        if LAT.sub(b'', a) != LAT.sub(b'', b):
            raise ValueError(f"{profile} changed outside TxSchedule")
        old, = LAT.findall(a)
        new, = LAT.findall(b)
        schedulers.add(new)
        # Compare ports, clocks, registers, resets, state transitions,
        # computation through wait_w, and the final latency addition.
        prefix = re.sub(rb"^  wire .*? (raw|product|cost|bias|cap);\n", b'',
                        new.split(b'  assign raw =')[0], flags=re.M)
        if prefix != old.split(b'  assign fixed =')[0] or \
                old.split(b'  assign latency =')[1] != new.split(b'  assign latency =')[1]:
            raise ValueError(f"{profile} state or interface changed")
        print(profile, 'only conversion changed')
    if len(schedulers) != 1:
        raise ValueError('different TxSchedule instances')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
