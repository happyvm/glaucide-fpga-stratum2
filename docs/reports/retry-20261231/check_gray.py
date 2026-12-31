#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that a stale timing report or changed synchronizer cannot pass."""
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'qualification-20261231'))
from timing import review_gray


def main(base):
    alerts = (base/'paths/methodology.rpt').read_text()
    review_gray(base/'route', base/'gray', alerts)
    with tempfile.TemporaryDirectory() as work:
        clone = Path(work)/'gray'
        shutil.copytree(base/'gray', clone)
        for file, old, new in [
            ('gray.tsv', 'SLICE_X6Y36', 'SLICE_X6Y37'),
            ('bit1_min.rpt', 'rgray_w2_reg[1]/D', 'rgray_w2_reg[2]/D'),
            ('bit1_min.rpt', '0.050ns', '0.000ns'),
            ('bit1_min.rpt', '0.215ns', '0.214ns'),
            ('bit1_max.rpt', '0.942ns', '0.941ns'),
        ]:
            target = clone/file
            original = target.read_text()
            if old not in original:
                raise ValueError(old)
            target.write_text(original.replace(old, new))
            try:
                review_gray(base/'route', clone, alerts)
            except ValueError:
                print(file, old, 'rejected')
            else:
                raise RuntimeError(old)
            finally:
                target.write_text(original)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
