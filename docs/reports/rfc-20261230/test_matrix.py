# SPDX-License-Identifier: Apache-2.0
"""Contrôles de la matrice, sans lancer Cargo."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import matrix as m


class MatrixTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.log = (m.HERE / "replay.txt").read_text()
        cls.files = {p.relative_to(m.ROOT): p.read_text() for base in ("rtl/tests", "rtl/src")
                     for p in (m.ROOT / base).rglob("*.rs")}
        cls.ids = m.inventory(cls.files)
        cls.first = cls.log.splitlines()[1]

    def test_order(self):
        lines = self.log.splitlines()
        lines[1], lines[2] = lines[2], lines[1]
        replay, evidence = m.extract("\n".join(lines), self.ids)
        self.assertEqual(self.log, replay)
        self.assertEqual(len(evidence), 307)

    def test_long_case_still_requires_a_result(self):
        notice = self.first.split(" ...")[0] + " has been running for over 60 seconds"
        both = notice + "\n" + self.first
        self.assertEqual(self.log, m.extract(self.log.replace(self.first, both, 1), self.ids)[0])
        for bad in (notice, self.first + "\n" + notice, "test unknown has " + both.split(" has ")[-1],
                    both.replace("60 seconds", "60 seconds ... FAILED")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                m.extract(self.log.replace(self.first, bad, 1), self.ids)

    def test_corrupt_log(self):
        for old, new in [(self.first, ""), (self.first, self.first + "\n" + self.first),
                         (" ... ok", " ... FAILED"), (" ... ok", " ... ignored"),
                         ("tests/client_sync.rs", "tests/wrong.rs"), ("20 passed", "19 passed"),
                         ("rfc1321_s3_", "rfc1321_s4_"), ("test result: ok.", "test result: FAILED.")]:
            with self.subTest(old=old, new=new), self.assertRaises(ValueError):
                m.extract(self.log.replace(old, new, 1), self.ids)
        with self.assertRaises(ValueError):
            m.extract(self.log.rsplit("test result:", 1)[0], self.ids)

    def test_missing_case(self):
        rules = m.read_rules()
        _, evidence = m.extract(self.log, self.ids)
        with self.assertRaisesRegex(ValueError, "missing"):
            m.assemble(self.files, self.ids, evidence, [r for r in rules if r[0] != rules[0][0]], None)

    def test_invalid_rule_or_anchor(self):
        row = list(m.read_rules()[0])
        with TemporaryDirectory() as td:
            folder = Path(td)
            row[2] = "NORMAL"
            (folder / "test.psv").write_text("|".join(row))
            with self.assertRaises(ValueError):
                m.read_rules(folder)
            (folder / "rfc5905.html").write_text('<a id="section-7.4"></a>')
            with self.assertRaises(ValueError):
                m.source(5905, "7.3", folder)
        for loc in ("rtl/src/arp32.rs:0", "rtl/src/arp32.rs:99999", "rtl/tests/csum.rs:12"):
            with self.subTest(loc=loc), self.assertRaises(ValueError):
                m.implementation(loc, self.files)


if __name__ == "__main__":
    unittest.main()
