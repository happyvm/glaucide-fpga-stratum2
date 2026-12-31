#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Identify either private implementation and verify the exact configuration bytes."""
import hashlib
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PAYLOAD = '3bd66a7c90a2078be8cbbeeeef991685320d56248ff158a2610cd28155f66ea5'


def configuration(data):
    start = data.index(b'\xff'*16)
    if start < 5 or data[start-5] != ord('e') or int.from_bytes(data[start-4:start], 'big') != len(data)-start:
        raise ValueError('invalid bitstream length')
    if hashlib.sha256(data[start:]).hexdigest() != PAYLOAD:
        raise ValueError('different FPGA configuration')
    print('PASS SFD configuration', len(data)-start, 'bytes')


def identify(root):
    paths = ['route/post_route.dcp', 'final/arty_sfd.bit']
    actual = ''.join(hashlib.sha256((root/name).read_bytes()).hexdigest()+'  '+name+'\n'
                     for name in paths)
    for folder in (HERE, HERE.parent/'retry-20261231'):
        if (folder/'images.sha256').read_text() == actual:
            print('PASS SFD reference', folder.name)
            return
    raise ValueError('unknown pair of DCP and bitstream')


if __name__ == '__main__':
    root = Path(sys.argv[1])
    if sys.argv[2:] == ['--reference']:
        identify(root)
    elif len(sys.argv) != 2:
        raise ValueError('expected build directory and optional --reference')
    configuration((root/'final/arty_sfd.bit').read_bytes())
