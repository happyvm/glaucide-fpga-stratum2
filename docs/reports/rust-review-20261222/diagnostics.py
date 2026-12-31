# SPDX-License-Identifier: Apache-2.0
"""Offline regression checks. Run from the repository root with Python 3."""
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path.cwd() / "tools" / "ntpperf"))

from sfd_latency import new_samples
from uart_exporter import Telemetry
from uart_load import snapshots


class DiagnosticTests(unittest.TestCase):
    def test_partial_uart(self):
        # 77 words. Word 59 is a valid selection, the last word is sync.
        line = "D 7" + " 00000000" * 57 + " 00000004 00000001" + " 00000000" * 17 + " 00100000\n"
        for size in (23, 44, 59):
            with self.subTest(words=size):
                t = Telemetry()
                self.assertTrue(t.ingest(line))
                self.assertIn("glaucide_synced 1\n", t.metrics())
                self.assertIn("glaucide_sfd_latency_sequence 1\n", t.metrics())
                accepted = t.ingest(line[:3 + 9 * size])  # timeout before LF
                actual = (accepted, "glaucide_synced 1\n" in t.metrics(),
                          "glaucide_sfd_latency_sequence 1\n" in t.metrics())
                self.assertEqual(actual, (False, True, True))

    def test_epoch_visible(self):
        bench = Path(__file__).with_name("epoch.sv")
        with tempfile.TemporaryDirectory() as tmp:
            sim = Path(tmp) / "epoch"
            subprocess.run(["iverilog", "-g2012", "-s", "tb", "-o", sim, bench,
                            "rtl/hdl/arty_debug_samples.v", "rtl/hdl/arty_debug_peers.v"],
                           check=True)
            lines = subprocess.check_output(["vvp", sim], text=True, timeout=10).splitlines()
        first, after = [line for line in lines if line.startswith("D ")]
        t = Telemetry()
        self.assertTrue(t.ingest(first))
        self.assertIn("glaucide_selected_valid 1\n", t.metrics())
        self.assertTrue(t.ingest(after))
        exported = t.metrics()
        self.assertIn("glaucide_selected_valid 0\n", exported)
        self.assertIn("glaucide_selected_epoch 1\n", exported)
        samples = next(snapshots([after]))[-1]
        for stage in ("raw", "filtered", "servo"):
            self.assertEqual(samples[stage]["epoch"], 0)
            labels = f'stage="{stage}",peer="0"'
            # Keep history identifiable or suppress stale measurements.
            with self.subTest(stage=stage):
                old = f'glaucide_sample_offset_seconds{{{labels}}} 1.0\n' in exported
                labelled = f'glaucide_sample_epoch{{{labels}}} 0\n' in exported
                self.assertFalse(old and not labelled)

    def test_sfd_wrap(self):
        samples, lost = new_samples(0xFFFFFFFF, 1, [1] * 16)
        self.assertEqual(([item[0] for item in samples], lost), ([0, 1], 0))

    def test_sfd_reset(self):
        # Adjacent 1 Hz snapshots, FPGA reset in between. A discontinuity
        # can either be signalled or produce an empty, rebased interval.
        try:
            samples, lost = new_samples(256, 0, [0] * 16)
        except ValueError:
            return
        self.assertEqual((len(samples), lost), (0, 0))


if __name__ == "__main__":
    unittest.main(verbosity=2)
