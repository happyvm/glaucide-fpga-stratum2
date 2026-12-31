#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recompile isolated edits of the Verilog and require the specific X02 check to fail."""
import argparse
from pathlib import Path
import subprocess
import tempfile

from replay import build, stimulus
from score import verify

TAG = 'assign stamps_data = {{{completed_cookie[75], completed_cookie[74:64]}, completed_cookie[63:0]}, stamp};'
MUTATIONS = {
    'capture': ('cap <= now;', "cap <= now ^ {63'b0, |cookie_head[63:0]};", 'SFD timestamp', 1),
    'client': (TAG, TAG.replace('completed_cookie[75]', '(completed_cookie[75] ^ |completed_cookie[63:0])'), 'event', 1),
    'slot': (TAG, TAG.replace('completed_cookie[74:64]', "(completed_cookie[74:64] ^ {10'b0, |completed_cookie[63:0]})"), 'event', 1),
    'cookie': (TAG, TAG.replace('}, completed_cookie[63:0]', "}, (completed_cookie[63:0] ^ {63'b0, |completed_cookie[63:0]})"), 'event', 1),
    'way': ('assign previous_tx = (main_hit ? xl_stamps_q[63:0] : xl_old_tx_q);',
            'assign previous_tx = xl_stamps_q[63:0];', 'historical SFD', 2),
}


def frozen(folder, top, cookies):
    build(folder, top, 8)
    lines = []
    with subprocess.Popen(['timeout', '120s', 'vvp', 'sim', '+li=0', '+promote'], cwd=folder,
                          text=True, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        try:
            for raw in proc.stdout:
                line = raw.rstrip()
                lines.append(line)
                if line.startswith('NEXT '):
                    n = int(line.split()[1])
                    if n <= 4:
                        stimulus(folder, 4, True, 'promote', n, cookies[n-1])
                        print(n, file=proc.stdin, flush=True)
            assert proc.wait() == 0 and 'NEXT 5' in lines
        finally:
            proc.stdin.close()
            if proc.poll() is None:
                proc.stdout.read()
    return lines


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('trace', type=Path, help='promote-4-1-8.log from replay.py')
    args = parser.parse_args()
    baseline = args.trace.read_text().splitlines()
    ref = verify(baseline)
    assert ref['old_hits'] == ref['hits'] == 1
    cookies = [int(line.split()[8], 16) for line in baseline if line.startswith('X02 DEC ')]
    assert len(cookies) == 4 and cookies[0] == cookies[1] == 0 and cookies[2] == cookies[3] != 0
    source = args.top.read_text()
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)
        assert verify(frozen(folder, args.top.resolve(), cookies)) == ref
        print('original PASS', flush=True)
        for label, (old, new, marker, index) in MUTATIONS.items():
            assert source.count(old) == 1 and new != old, label
            copy = folder / 'mutant.v'
            copy.write_text(source.replace(old, new))
            trace = frozen(folder, copy, cookies)
            try:
                verify(trace)
            except AssertionError as error:
                if not error.args or error.args[0][:2] != (marker, index):
                    raise
                print(label, 'detected', marker, index, flush=True)
            else:
                raise RuntimeError(f'{label} escaped detection')


if __name__ == '__main__':
    main()
