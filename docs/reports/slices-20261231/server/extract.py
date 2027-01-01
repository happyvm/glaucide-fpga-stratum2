#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract the native server and compare all surrounding generated logic."""
from pathlib import Path
import subprocess
import sys


def split(path):
    head, rest = path.read_text().split('module arty_top_core_server(')
    module, tail = rest.split('endmodule', 1)
    # TxHDL adds this one name-disambiguation comment in the indexed version.
    head = head.replace('// `let last` is the wire last_w.\n', '')
    return (head, tail), 'module server(' + module + 'endmodule\n'


def extract(tree, reference, work):
    work.mkdir()
    contents = {}
    for profile, key in [('rtl', 'rtl'), ('plain', 'plain'), ('server', 'server'),
                         ('native', 'server'), ('full', 'rtl')]:
        for filename in ['arty_reset.v', 'arty_top_board.v', 'files.f']:
            if (tree/profile/filename).read_bytes() != (reference/profile/filename).read_bytes():
                raise ValueError(f'{profile}: changed {filename}')
        context, source = split(tree/profile/'arty_top.v')
        if context != split(reference/profile/'arty_top.v')[0]:
            raise ValueError(f'{profile}: other generated logic changed')
        if key in contents and contents[key] != source:
            raise ValueError(f'{profile}: unexpected server implementation')
        contents[key] = source
        print(profile, 'uses', key, flush=True)
    process(contents, work)


def process(contents, work):
    for profile, source in contents.items():
        folder = work/profile
        folder.mkdir()
        (folder/'server.v').write_text(source)
        with (folder/'read.log').open('w') as log:
            subprocess.run(['yosys', '-Q', '-p',
                            'read_verilog server.v; proc; memory_collect; opt_clean; write_json server.json'],
                           check=True, cwd=folder, stdout=log, stderr=subprocess.STDOUT)


if __name__ == '__main__':
    if sys.argv[1] == '--sfd':
        tree, base, work = map(Path, sys.argv[2:])
        ctx, body = split(tree/'arty_top.v')
        if ctx != split(base/'arty_top.v')[0] or (
                (tree/'arty_top_board.v').read_bytes() != (base/'arty_top_board.v').read_bytes()):
            raise ValueError('SFD: other logic changed')
        process({'sfd': body}, work)
    else:
        extract(*map(Path, sys.argv[1:]))
