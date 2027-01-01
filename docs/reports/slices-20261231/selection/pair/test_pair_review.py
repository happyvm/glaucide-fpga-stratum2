#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that each exceptional synchronizer placement is specific to one image."""
from pathlib import Path
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from check import timing


@unittest.skipUnless(__name__ == "__main__" and len(sys.argv) > 1, "requires local pair reports")
class Placement(unittest.TestCase):
    def test_inventory(self):
        for name, count, other in [('rem', 9, 'square'), ('square', 6, 'rem')]:
            area = runs/name/'area'
            text = (area/'paths/methodology.rpt').read_text()
            args = area/'route', area/'gray'
            ref = HERE/name/'gray.tsv'
            sync = HERE/name/'sync.tsv'
            with self.subTest(name=name):
                self.assertEqual(timing.review_gray(*args, text, reference=ref, sync_reference=sync), count)
                with self.assertRaises(ValueError):
                    timing.review_gray(*args, text, reference=ref, sync_reference=HERE/other/'sync.tsv')
                with self.assertRaises(ValueError):
                    timing.review_gray(*args, text.replace('misses/req2_reg', 'misses/req3_reg'),
                                       reference=ref, sync_reference=sync)
                with self.assertRaises(ValueError):
                    timing.review_gray(*args, text + '\nu_top/core/sync/samples/req1_reg\n',
                                       reference=ref, sync_reference=sync)


if __name__ == '__main__':
    runs = Path(sys.argv.pop(1))
    unittest.main()
