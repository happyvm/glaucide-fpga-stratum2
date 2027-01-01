#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Isolate the generated filter, check the rest of each top, prove the actual pair."""
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'simplicity'))
from filter import prove, require


def split(path):
    text = path.read_text()
    marker = 'module arty_top_core_sync_engine_filter('
    if marker not in text:
        marker = 'module arty_top_core_sync_filter('
    head, tail = text.split(marker)
    body, rest = tail.split('endmodule', 1)
    return (head, marker, rest), '(' + body + 'endmodule\n'


def verify(old, new, work):
    work.mkdir()
    context, source = split(old / 'arty_top.v')
    other, trial = split(new / 'arty_top.v')
    require(context == other, 'unexpected difference outside filter')
    for file in ('arty_top_board.v', 'arty_reset.v', 'files.f'):
        if (old/file).is_file() or (new/file).is_file():
            require((old/file).read_bytes() == (new/file).read_bytes(), file)
    prove(work, source, trial, split_states=True)


if __name__ == '__main__':
    verify(*map(Path, sys.argv[1:]))
