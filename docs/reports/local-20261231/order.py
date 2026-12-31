#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the Rust schedule change only permuted instances and wire names."""
import csv
from hashlib import sha256
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent


def checked(folder, reference):
    with reference.open() as stream:
        hashes = {row['profile']: row['sha256'] for row in csv.DictReader(stream)}
    if set(hashes) != set('server native plain rtl full'.split()):
        raise ValueError('incomplete inventory')
    for profile, expected in hashes.items():
        raw = (folder/profile/'arty_top.v').read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise ValueError(f'wrong input for {profile}')
        yield profile, raw.decode()


def split(source):
    entries = re.findall(r'^module (\w+)\b(.*?^endmodule\n)', source, re.M | re.S)
    blocks = dict(entries)
    if len(blocks) != len(entries) or len(blocks) != source.count('\nendmodule\n'):
        raise ValueError('ambiguous modules')
    return blocks


def normalize(core):
    # Generator assigns suffixes in declaration order. Preserve identity
    # within each instance, including all three distinct server constants.
    ties = re.findall(r'^  wire (?:\[\d+:0\] )?(\w+_tie)\d+;$', core, re.M)
    counters = {}
    mapping = {}
    for match in re.finditer(r'^  wire (?:\[\d+:0\] )?((\w+_tie)\d+);$', core, re.M):
        net, prefix = match.groups()
        counters[prefix] = counters.get(prefix, 0) + 1
        mapping[net] = prefix + str(counters[prefix])
    if len(mapping) != len(ties) or len(ties) != 11:
        raise ValueError('unexpected ties')
    core = re.sub(r'\b\w+_tie\d+\b', lambda m: mapping[m[0]], core)
    groups = []
    for pattern, count in [(r'^  wire (?:\[\d+:0\] )?\w+_tie\d+;$', 11),
                           (r'^  assign \w+_tie\d+ = [^;]+;$', 11),
                           (r'^  arty_top_core_(?:eth_tx eth_tx|server server)\(\n[^;]+\);$', 2)]:
        matches = re.findall(pattern, core, re.M)
        if len(matches) != count:
            raise ValueError(pattern)
        groups.append(sorted(matches))
        core = re.sub(pattern, '', core, flags=re.M)
    return core, groups


def main(old, new):
    before = dict(checked(old, HERE.parent/'t3-path-20261231/profiles.csv'))
    for profile, source in checked(new, HERE/'profiles.csv'):
        if profile in ('native', 'server'):
            if before[profile] != source:
                raise ValueError(profile)
            print(profile, 'identical')
            continue
        a, b = split(before[profile]), split(source)
        if normalize(a.pop('arty_top_core')) != normalize(b.pop('arty_top_core')) or a != b:
            raise ValueError('logic or wiring changed: ' + profile)
        print(profile, len(a), 'identical submodules and equivalent core wiring')


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
