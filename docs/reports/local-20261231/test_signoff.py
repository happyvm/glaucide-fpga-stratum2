#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative controls for a complete Vivado report directory, without modifying it."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import re
import sys
import tempfile

import signoff


def verify(folder):
    with redirect_stdout(StringIO()):
        signoff.main(folder)


def main(source):
    source = source.resolve()
    with tempfile.TemporaryDirectory() as work:
        folder = Path(work)/'final'
        folder.mkdir()
        for name in ('route', 'paths'):
            (folder.parent/name).symlink_to(source.parent/name, target_is_directory=True)
        for file in source.iterdir():
            (folder/file.name).symlink_to(file)
        verify(folder)
        for name, pattern, replacement in [
            ('routed.xdc', r'CONFIG_VOLTAGE 3\.3', 'CONFIG_VOLTAGE 1.8'),
            ('electrical.rpt', r'\| DPIP-1 ', '| OTHER-1 '),
            ('Slow.rpt', r'^  Slow +Yes +Yes', '  Slow No No'),
            ('Fast.rpt', r'unconstrained_internal_endpoints \(0\)', 'unconstrained_internal_endpoints (1)'),
            ('stress.rpt', r' +0\.000 +0 +[1-9]\d+ +', ' -0.001 1 1 '),
            ('rx.rpt', r'Delay: +31\.000ns', 'Delay: 30.000ns'),
            ('tx.rpt', r'Delay: +-1\.000ns', 'Delay: 0.000ns'),
            ('io.tsv', r'^eth_rx_dv\tmin\t.*$', ''),
            ('dsp.tsv', r'\tmin\t[.0-9]+$', '\tmin\t-0.010'),
            ('cross.tsv', r'^max\teth_tx_clk\tclkout0_sys\t(.*)\t[.0-9]+$', r'max\teth_tx_clk\tclkout0_sys\t\1\t12.000'),
        ]:
            target = folder/name
            modified, count = re.subn(pattern, replacement, target.read_text(), count=1, flags=re.M)
            if count != 1:
                raise ValueError(f'no input for control {name}')
            # Replace only the temporary link. Keep source reports read-only.
            target.unlink()
            target.write_text(modified)
            try:
                verify(folder)
            except ValueError:
                print(name, 'rejected')
            else:
                raise ValueError(f'missed change in {name}')
            target.unlink()
            target.symlink_to(source/name)
        verify(folder)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
