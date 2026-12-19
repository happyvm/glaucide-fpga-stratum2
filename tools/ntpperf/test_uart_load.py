# SPDX-License-Identifier: Apache-2.0
"""Run with python3 -m unittest discover tools/ntpperf."""
import csv
import io
import json
import re
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

import uart_load as uart
from uart_exporter import Telemetry
from sfd_latency import new_samples


def line(seq, *, valid=True, offset=-1, counts=None, flags=1 << 20):
    words = [0] * 26 if counts is None else list(counts)
    header = (int(valid) << 30) | seq
    for _, names in uart.RECORDS:
        words.append(header)
        for name in names:
            value = offset if name == "offset" else 1 << 32
            words.extend([(value >> 32) & 0xFFFFFFFF, value & 0xFFFFFFFF])
    return "D 7 " + " ".join(f"{word:08X}" for word in words + [flags])


def rows(lines, summary=False):
    output = io.StringIO()
    assert uart.decode(lines, output, summary)
    return list(csv.DictReader(io.StringIO(output.getvalue())))


class LoadSnapshots(unittest.TestCase):
    def test_short_sync_transitions_are_retained_in_status_counters(self):
        telemetry = Telemetry()
        flags = (5 << 28) | (2 << 26) | (1 << 24) | (4 << 21) | (1 << 20) | (1 << 19)
        self.assertTrue(telemetry.ingest(line(1, flags=flags)))
        metrics = telemetry.metrics()
        for name, value in [("empty_selection_count_saturated", 5), ("servo_loss_count_saturated", 2),
                            ("sync_loss_count_saturated", 1), ("servo_state", 4), ("servo_synced", 1)]:
            self.assertIn(f"glaucide_{name} {value}\n", metrics)

    def test_legacy_and_counter_rollover(self):
        old = "D 7 FFFFFFFF" + " 00000000" * 22
        new = "12:00:01 D 7 00000001" + " 00000000" * 21 + " 00100000"
        data, = rows(["boot", old, "D 7", new])
        self.assertEqual((data["timestamp"], data["synced"], data["rx_end"]),
                         ("12:00:01", "1", "2"))
        self.assertNotIn("raw_offset_ns", data)
        with self.assertRaises(ValueError):
            rows([old, line(1)])
        with self.assertRaises(ValueError):
            rows([old], summary=True)

    def test_invalid_stale_and_skipped_updates(self):
        lines = [line(uart.SEQ_MASK), line(0), line(0), line(1, valid=False), line(4)]
        data = rows(lines)
        self.assertEqual([x["servo_new"] for x in data], ["1", "0", "1", "3"])
        self.assertEqual([x["servo_offset_ns"] for x in data], ["-0.233", "", "", "-0.233"])
        self.assertEqual(data[-1]["filtered_delay_ns"], "1000000000.000")
        self.assertTrue(all(x["observations"] == "2" for x in rows(lines, True)))

    def test_percentiles_are_absolute_but_median_is_signed(self):
        lines = [line(0), line(1, offset=-(1 << 32)), line(2, offset=1 << 31)]
        summary = rows(lines, True)
        raw, = [r for r in summary if r["stage"] == "raw" and r["field"] == "offset"]
        self.assertEqual(raw["p99_abs_ns"], "1000000000.000")
        self.assertEqual(raw["median_ns"], "-250000000.000")

    def test_partial_lines_and_snapshot_length(self):
        sample = line(1)
        self.assertEqual(len(sample) + 1, 400)
        self.assertFalse(uart.decode([sample[:-9], sample + " 00000000", sample[:-1]], io.StringIO()))

    def test_peer_diagnostics_and_exporter(self):
        old = line(1).split()
        new_words = [int(x, 16) for x in old[2:]]
        new_words[26:26] = [1, 2, 3, 4, 5, 6]
        new_words[-1:-1] = [0x4d406, 7, 0, 0xffffffff, 0, 0xffffffff, 0, 0xffffffff, 4]
        new_line = "D 7 " + " ".join(f"{word:08X}" for word in new_words)
        _, _, _, counts, samples = next(uart.snapshots([new_line]))
        self.assertEqual(counts[-6:], [1, 2, 3, 4, 5, 6])
        self.assertEqual(samples["diagnostic"]["peer0_reach"], 0x35)
        self.assertEqual(samples["diagnostic"]["peer0_age_seconds"], 7)
        self.assertIsNone(samples["diagnostic"]["peer1_age_seconds"])
        decoded, = rows([new_line, new_line])
        self.assertEqual(decoded["peer0_stratum"], "1")
        self.assertEqual(decoded["selected_valid"], "1")
        telemetry = Telemetry()
        self.assertIn("glaucide_uart_up 0", telemetry.metrics())
        self.assertTrue(telemetry.ingest(new_line))
        metrics = telemetry.metrics()
        self.assertIn('glaucide_peer_reach{peer="0"} 53', metrics)
        self.assertIn("glaucide_upstream_cmac_reject_total 2", metrics)
        self.assertNotIn('glaucide_peer_age_seconds{peer="1"}', metrics)
        dashboard = json.loads((Path(__file__).parent / "grafana-peer-diagnostics.json").read_text(encoding="utf-8"))
        exported = set(re.findall(r"^glaucide_\w+", metrics, re.MULTILINE))
        # The synthetic line leaves the three measurement records valid.
        used = {name for panel in dashboard["panels"] for target in panel["targets"]
                for name in re.findall(r"\bglaucide_\w+", target["expr"])}
        self.assertLessEqual(used, exported)
        stamp, snapshot = telemetry.latest
        telemetry.latest = (stamp - 6, snapshot)
        self.assertEqual(telemetry.metrics(), "glaucide_uart_up 0\n")

    def test_sfd_ring_snapshot_and_exporter(self):
        words = [int(x, 16) for x in line(1).split()[2:]]
        words[26:26] = [0] * len(uart.REJECTS)
        words[-1:-1] = [0] * uart.PEER_WORDS
        samples = [0x40000099, 0x800000ab] + [0] * 14
        words[-1:-1] = [2, 1, *samples]
        extended = "D 7 " + " ".join(f"{word:08X}" for word in words)
        _, _, _, _, parsed = next(uart.snapshots([extended]))
        self.assertEqual(parsed["sfd"], {"seq": 2, "invalid": 1, "words": samples})
        telemetry = Telemetry()
        self.assertTrue(telemetry.ingest(extended))
        self.assertIn("glaucide_sfd_latency_sequence 2", telemetry.metrics())
        self.assertIn('glaucide_sfd_latency_word{slot="1"} 2147483819', telemetry.metrics())
        row, = rows([extended, extended])
        self.assertEqual(row["sfd_word0"], str(samples[0]))
        self.assertEqual(row["sfd_invalid"], "1")

    def test_sfd_sequence_wrap_and_overrun(self):
        words = [0] * 16
        words[15] = 0x40000080
        words[0] = 0xC0000100
        values, lost = new_samples(0xFFFFFFFF, 1, words)
        self.assertEqual([(v[0], v[1], v[2]) for v in values], [(0, 1, 128), (1, 3, 256)])
        self.assertEqual(lost, 0)
        values, lost = new_samples(0, 20, words)
        self.assertEqual((len(values), lost, values[0][0], values[-1][0]), (16, 4, 5, 20))

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus")
    def test_sfd_probe_ring_hdl(self):
        hdl = Path(__file__).resolve().parents[2] / "rtl" / "hdl"
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "sfd.vvp"
            subprocess.run(["iverilog", "-g2012", "-s", "arty_debug_sfd_tb", "-o", image,
                            hdl / "arty_debug_sfd.v", hdl / "tests/arty_debug_sfd_tb.v"], check=True)
            self.assertIn("PASS SFD", subprocess.check_output(["vvp", image], text=True, timeout=15))

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus")
    def test_peer_monitor_hdl(self):
        hdl = Path(__file__).resolve().parents[2] / "rtl" / "hdl"
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "peers.vvp"
            subprocess.run(["iverilog", "-g2012", "-o", image, hdl / "arty_debug_peers.v",
                            hdl / "tests/arty_debug_peers_tb.v"], check=True)
            self.assertIn("PASS", subprocess.check_output(["vvp", image], text=True, timeout=15))

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus")
    def test_uart_snapshot_alignment_and_reset(self):
        hdl = Path(__file__).resolve().parents[2] / "rtl" / "hdl"
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "uart.vvp"
            subprocess.run(["iverilog", "-g2012", "-s", "arty_debug_uart_tb", "-o", image,
                            hdl / "arty_debug_uart.v", hdl / "tests/arty_debug_uart_tb.v"],
                           check=True)
            self.assertIn("PASS UART", subprocess.check_output(["vvp", image], text=True, timeout=30))

    @unittest.skipUnless(shutil.which("iverilog") and shutil.which("vvp"), "needs Icarus")
    def test_full_verilog_serial_stream(self):
        hdl = Path(__file__).resolve().parents[2] / "rtl" / "hdl"
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / "samples.vvp"
            subprocess.run(["iverilog", "-g2012", "-o", image, hdl / "arty_debug_uart.v",
                            hdl / "arty_debug_samples.v", hdl / "tests/arty_debug_samples_tb.v"],
                           check=True)
            log = subprocess.check_output(["vvp", image], text=True, timeout=15)
        row, = rows(log.splitlines())
        self.assertEqual([row[k] for k in uart.XLEAVE], ["1", "1", "0", "2"])
        self.assertEqual([row[f"{s}_peer"] for s, _ in uart.RECORDS], ["2", "1", "3"])
        self.assertEqual([row[f"{s}_epoch"] for s, _ in uart.RECORDS], ["1", "0", "1"])
        self.assertEqual(row["raw_offset_ns"], "-500000000.000")
        self.assertEqual(row["raw_delay_ns"], "1000000000.000")
        self.assertEqual(row["filtered_offset_ns"], "250000000.000")
        self.assertEqual(row["filtered_delay_ns"], "125000000.000")
        self.assertEqual(row["filtered_jitter_ns"], "62500000.000")
        self.assertEqual(row["servo_offset_ns"], "-250000000.000")
        self.assertEqual(row["servo_jitter_ns"], "31250000.000")


if __name__ == "__main__":
    unittest.main()
