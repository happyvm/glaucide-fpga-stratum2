#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A new BRAM inventory must never be treated as the normal 57 warnings."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]/'qualification-20261231'))
import timing
RUN = None


class Review(unittest.TestCase):
    def test_scoped_bram_inventory(self):
        if RUN is None:
            self.skipTest("requires routed BRAM reports")
        f = RUN/'route/reports'
        p = RUN/'paths'
        reports = [x.read_text() for x in (f/'timing_hold50.rpt', p/'exceptions.rpt',
                   p/'ignored.rpt', p/'check.rpt', f/'bitstream_checks.rpt', p/'methodology.rpt')]
        options = dict(extra_gray=True, reviewed_pdrc=3)
        timing.verify(*reports, **options, block_trial=True)
        with self.assertRaisesRegex(ValueError, 'methodology drift'):
            timing.verify(*reports, **options)
        reports[-1] = reports[-1].replace('open6m_chan/mem_reg_4', 'open6m_chan/mem_reg_5')
        with self.assertRaisesRegex(ValueError, 'memory placement'):
            timing.verify(*reports, **options, block_trial=True)


if __name__ == '__main__':
    RUN = Path(sys.argv.pop(1))
    unittest.main()
