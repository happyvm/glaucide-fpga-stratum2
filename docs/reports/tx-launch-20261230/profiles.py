#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check the launch/bias pair in each generated profile against the previous top."""
import csv
from hashlib import sha256
from pathlib import Path
import subprocess
import sys


def replace_one(src, old, new):
    if src.count(old) != 1:
        raise ValueError(f'not a unique assignment: {old!r}')
    return src.replace(old, new)


def expected(before, split):
    # Independent reference, in NTP fractional units rounded to nearest.
    launch = ((20 << 32) + 500_000_000) // 1_000_000_000
    registered = ((60 << 32) + 500_000_000) // 1_000_000_000
    mode = int(split)
    text = replace_one(before, '  assign sfd = o_sfd;',
                       f'  assign sfd = ({mode} ? pre_sfd : o_sfd);')
    text = replace_one(text, '  wire bad_e;\n  wire [63:0] now;',
                       '  wire bad_e;\n  wire [63:0] bias;\n  wire [63:0] now;')
    return replace_one(text, f"  assign now = (time_rw[95:32] - 64'h{registered:x});",
                       f"  assign bias = ({mode} ? 64'b{launch:064b} : 64'b{registered:064b});\n"
                       "  assign now = (time_rw[95:32] - bias);")


def main():
    old, new, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    work.mkdir(parents=True, exist_ok=False)
    keys = work / 'synthetic.keys'
    keys.write_text(''.join(f'{i} AES128 HEX:{i:032x}\n' for i in range(1, 1025)))
    native = ['--with-client', '--native32']
    split = native + ['--split-clocks', '--fr-upstream']
    signed = split + [f'--cmac-server-keys={keys}']
    profiles = {'server': [], 'native': native, 'plain': split, 'rtl': signed,
                'full': signed + ['--full-metadata']}
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['profile', 'modules', 'marker', 'bias', 'v3_sha256', 'v4_sha256'])
    for name, args in profiles.items():
        def generate(binary, version):
            dest = work / version / name
            subprocess.run([binary, dest, *args], stdout=sys.stderr, check=True)
            return (dest / 'arty_top.v').read_bytes()

        before = generate(old, 'v3')
        after = generate(new, 'v4')
        early = '--split-clocks' in args
        if expected(before.decode(), early).encode() != after:
            raise ValueError(f'unexpected RTL difference in {name}')
        out.writerow([name, before.count(b'module arty_top'), 'launch' if early else 'registered',
                      86 if early else 258, sha256(before).hexdigest(), sha256(after).hexdigest()])


if __name__ == '__main__':
    main()
