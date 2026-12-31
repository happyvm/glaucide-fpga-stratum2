#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the RX monitor detects four precise corruptions in temporary RTL copies."""
from pathlib import Path
import sys
import tempfile

from replay import build, simulate, step_mii

CASES = (
    ('bias', 5154,
     "assign stamp = {time_rw[15:0], (raw - 64'h1ee)};",
     "assign stamp = {time_rw[15:0], (raw - 64'h1ed)};",
     'bias or generation'),
    ('metadata', 5154,
     'assign n_rxts = (pick6 ? meta6_data[79:16] : meta4_data[79:16]);',
     "assign n_rxts = (pick6 ? meta6_data[79:16] : meta4_data[79:16]) ^ 64'd1;",
     'metadata'),
    ('epoch', 5162,
     "assign wrong_epoch = (exhausted | (1'h1 & (epoch != (pick6 ? meta6_data[15:0] : meta4_data[15:0]))));",
     'assign wrong_epoch = exhausted;',
     'reply set'),
    ('alarm', 5154,
     "assign li = (alarm ? 2'b11 : (1 ? stratum[7:6] : 2'b00));",
     "assign li = 2'b00;",
     'wire status'),
)


def main():
    if not __debug__:
        raise RuntimeError('enable Python assertions')
    source = Path(sys.argv[1]).read_text()
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        copy = root / 'copy.v'
        step_mii.stimulus(root / 'mii.hex', 6, True)
        for label, ticks, old, new, expected in CASES:
            if source.count(old) != 1:
                raise RuntimeError(f'unexpected number of {old} assignments')
            copy.write_text(source.replace(old, new))
            build(copy, root, 25)
            try:
                simulate(root, 25, 6, True, 2, ticks)
            except AssertionError as fault:
                if fault.args != (expected,):
                    raise
                print(label, 'detected', flush=True)
            else:
                raise RuntimeError(f'not detected: {label}')


if __name__ == '__main__':
    main()
