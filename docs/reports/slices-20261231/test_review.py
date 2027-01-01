#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the area accounting and the placement-specific audit on local reports."""
from pathlib import Path
import tempfile
import sys
import unittest

from check import HERE, timing
from occupancy import summarize


class Occupancy(unittest.TestCase):
    def test_shared_site_and_dual_lut(self):
        with tempfile.TemporaryDirectory() as work:
            sites = Path(work) / "sites.tsv"
            sites.write_text("site\tbel\towner\nSLICE_X0Y0\tSLICEL.A5LUT\tclient\n"
                             "SLICE_X0Y0\tSLICEL.A6LUT\tclient\n"
                             "SLICE_X0Y0\tSLICEL.BFF\tserver\n"
                             "SLICE_X0Y1\tSLICEM.A5FF\tclient\n")
            report = Path(work) / "utilization.rpt"
            report.write_text("| Slice | 2 |\n| Slice LUTs | 1 |\n| Slice Registers | 2 |\n")
            counts = summarize(sites, report, False)
            self.assertEqual(counts["client"]["share"], 1.5)
            self.assertEqual(counts["client"]["no_lut"], 1)
            self.assertEqual(counts["server"]["share"], 0.5)
            self.assertEqual(counts["server"]["exclusive"], 0)
            report.write_text(report.read_text().replace("LUTs | 1", "LUTs | 2"))
            with self.assertRaises(ValueError):
                summarize(sites, report, False)


@unittest.skipUnless(__name__ == "__main__" and len(sys.argv) > 1, "requires local area reports")
class Review(unittest.TestCase):
    def test_alert_is_never_ignored(self):
        reports = area / "route/reports"
        paths = area / "paths"
        texts = [f.read_text() for f in (reports/"timing_hold50.rpt", paths/"exceptions.rpt",
                 paths/"ignored.rpt", paths/"check.rpt", reports/"bitstream_checks.rpt",
                 paths/"methodology.rpt")]
        timing.verify(*texts, extra_gray=True, control_sets=1243)
        for count in (None, 1242):
            with self.assertRaises(ValueError):
                timing.verify(*texts, extra_gray=True, control_sets=count)
        with self.assertRaises(ValueError):
            timing.verify(*texts[:-1], texts[-1].replace("ULMTCS-1", "UNEXPECTED-1"),
                          extra_gray=True, control_sets=1243)

    def test_gray_reference_is_specific(self):
        args = (area / "route", area / "gray", (area/"paths/methodology.rpt").read_text())
        timing.review_gray(*args, reference=HERE/"area/gray.tsv")
        for path in (None, HERE/"high/gray.tsv"):
            with self.assertRaises(ValueError):
                timing.review_gray(*args, reference=path)


if __name__ == "__main__":
    area = Path(sys.argv.pop(1))
    unittest.main()
