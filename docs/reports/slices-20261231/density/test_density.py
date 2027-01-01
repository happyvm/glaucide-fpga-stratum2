# SPDX-License-Identifier: Apache-2.0
"""Exercise accounting, including control-set drift and paired LUT outputs."""
from pathlib import Path
import tempfile
import unittest

from measure_density import measure


class Density(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name)
        reports = self.folder/'route/reports'
        reports.mkdir(parents=True)
        (reports/'utilization.rpt').write_text('| Unique Control Sets | 3 |\n| Slice | 4 |\n')
        (self.folder/'sites.tsv').write_text(
            'site\tbel\towner\na\tSLICEM.A5LUT\ts\na\tSLICEM.A6LUT\ts\na\tSLICEM.BFF\ts\n'
            'b\tSLICEL.C6LUT\ts\nc\tSLICEL.DFF\ts\nd\tSLICEL.CARRY4\ts\n')
        self.controls = self.folder/'controls.rpt'
        self.controls.write_text(
            '| Total control sets | 3 |\n| Minimum number of control sets | 2 |\n'
            '| Addition due to synthesis replication | 0 |\n'
            '| Addition due to physical synthesis replication | 1 |\n'
            '| Unused register locations in slices containing registers | 5 |\n'
            '| >= 0 to < 4 | 2 |\n'
            '| clk_net | t | u_reset/rst_net_repN_2 | 1 | 3 | 3.00 |\n'
            '| clk_net |   | u_reset/rst_net_repN | 3 | 4 | 1.33 |\n'
            '| clk_sys |   | u_reset/rst | 1 | 1 | 1.00 |\n')

    def test_sites_and_groups(self):
        self.assertEqual(measure(self.folder), [3, 2, 0, 1, 2, 5, 1, 1, 2, 2, 1, 1, 1, 1, 4])

    def test_driver_named_sys_reset(self):
        original = self.controls.read_text()
        for suffix in ('', '_repN', '_repN_20'):
            name = 'u_reset/reset_sys_q_reg_0[0]' + suffix
            self.controls.write_text(original.replace('u_reset/rst |', name + ' |'))
            self.assertEqual(measure(self.folder)[6:10], [1, 1, 2, 2])
        self.controls.write_text(original.replace('u_reset/rst |', 'u_reset/reset_phy_q_reg_0[0] |'))
        with self.assertRaises(ValueError):
            measure(self.folder)

    def test_reject_inconsistent_reports(self):
        original = self.controls.read_text()
        for before, after in [('sets | 2', 'sets | 3'), ('< 4 | 2', '< 4 | 3'),
                              ('clk_sys', 'clk_other')]:
            self.controls.write_text(original.replace(before, after))
            with self.assertRaises(ValueError):
                measure(self.folder)
        self.controls.write_text(original)
        (self.folder/'sites.tsv').write_text('site\tbel\towner\n')
        with self.assertRaises(ValueError):
            measure(self.folder)


if __name__ == '__main__':
    unittest.main()
