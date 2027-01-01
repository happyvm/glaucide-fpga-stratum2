#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Specialize four instances in a private copy of the generated split top."""
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
WIDTHS = dict(u6m=352, open6m=273, n6m=300, s6m=284)


def replace(text, kind):
    if kind not in ('distributed', 'block', 'banks'):
        raise ValueError(kind)
    for name, width in WIDTHS.items():
        key = f'arty_top_txhdl_chan #(.W({width})) {name}_chan('
        if text.count(key) != 1:
            raise ValueError(key)
        text = text.replace(key, key.replace('arty_top_txhdl_chan', 'metadata_'+kind))
    source = HERE.parent/'banks' if kind == 'banks' else HERE
    return text + '\n' + (source / (kind+'.v')).read_text()


if __name__ == '__main__':
    source, dest = map(Path, sys.argv[1:3])
    dest.mkdir(parents=True)
    for filename in ['arty_reset.v', 'arty_top_board.v', 'files.f']:
        shutil.copyfile(source/filename, dest/filename)
    (dest/'arty_top.v').write_text(replace((source/'arty_top.v').read_text(), sys.argv[3]))
