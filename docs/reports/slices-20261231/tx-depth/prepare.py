#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Specialize only the private SFD copy. Reuse its existing single-entry stage."""
from pathlib import Path
import shutil
import sys

PAIRS = dict(rm='rp', q4='y4', q6='y6', cq4='cy4', cq6='cy6', uq4='uy4', uq6='uy6',
             ut4r='ut4p', ut6r='ut6p', h0='p0', h1='p1', h2='p2')
WIDTH = dict(zip(PAIRS, [195,97,194,97,194,113,210,81,179,48,48,48], strict=True))


def replace(text):
    if text.count('module arty_top_txhdl_chan_event #(') != 1:
        raise ValueError('missing registered stage')
    for name, width in WIDTH.items():
        key = f'arty_top_txhdl_chan #(.W({width})) {name}_chan('
        if text.count(key) != 1:
            raise ValueError(key)
        text = text.replace(key, key.replace('txhdl_chan', 'txhdl_chan_event'))
    return text


if __name__ == '__main__':
    source, dest = map(Path, sys.argv[1:])
    dest.mkdir()
    for filename in ['arty_reset.v', 'arty_top_board.v', 'files.f']:
        shutil.copyfile(source/filename, dest/filename)
    (dest/'arty_top.v').write_text(replace((source/'arty_top.v').read_text()))
