# SPDX-License-Identifier: Apache-2.0
"""Run the missing neighbours of the archived TX stimulus matrix in Icarus."""
from concurrent.futures import ThreadPoolExecutor
import csv
from itertools import product
from pathlib import Path
import subprocess
import sys
import tempfile

BASE = Path(__file__).resolve().parents[1] / "tx-wait-20261222"
sys.path.insert(0, str(BASE))
sys.path.insert(0, str(BASE.parents[2]))
import measure


def missing():
    grid = set(product((4, 6), (0, 1), (0, 4, 6), (0, 4, 6)))
    with (BASE / "results.csv").open(newline="") as stream:
        known = {(int(r["version"]), int(r["cmac"]), int(r["prev"]), int(r["following"]))
                 for r in csv.DictReader(stream)
                 if r["extra_gap_ns"] == "0" and
                 r["following_bytes"] == ("1452" if r["following"] != "0" else "0")}
    if not known <= grid:
        raise ValueError("unexpected archived case")
    return [(*case, 0, 1452) for case in sorted(grid - known)]


def grants(case):
    with tempfile.TemporaryDirectory() as work:
        with (Path(work) / "mii.hex").open("w") as stream:
            measure.stimulus(stream, *case)
        proc = subprocess.run(["vvp", measure.simulator], cwd=work, capture_output=True,
                              text=True, timeout=120, check=True)
        reference = measure.decode(proc.stdout, case)
        line, = [line for line in proc.stdout.splitlines() if line.startswith("GRANTS ")]
        fields = "both4 both6 both_eth wait4 wait6 wait_eth udp4 udp6 arp ip4 ip6 other"
        values = dict(zip(fields.split(), map(int, line.split()[1:]), strict=True))
        assert values["udp4"] + values["udp6"] == 1
        assert values["ip4"] + values["ip6"] == 1 + bool(case[2]) + bool(case[3])
        assert values["arp"] == 1 and values["other"] == 0
        return dict(reference, **values)


def main():
    if not __debug__:
        raise RuntimeError("measure.decode requires Python assertions")
    observe = sys.argv[1:] == ["--grants"]
    cases = (list(measure.cases()) if observe else []) + missing()
    monitor = ["-s", "grant_watch", Path(__file__).with_name("grant_watch.sv")] if observe else []
    if not cases:
        raise SystemExit("grid already complete")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        keys = root / "public.keys"
        keys.write_text(f"1 AES128 HEX:{measure.KEYS[1]}\n")
        subprocess.run(["target/release/top_gen", root, "--with-client", "--native32",
                        "--split-clocks", f"--cmac-server-keys={keys}"],
                       stdout=sys.stderr, check=True)
        measure.simulator = root / "sim"
        subprocess.run(["iverilog", "-g2012", "-s", "arty_channels_tb", "-s", "watch",
                        "-o", measure.simulator, root / "arty_top.v", measure.TB,
                        measure.MONITOR, *monitor], check=True)
        with ThreadPoolExecutor(4) as pool:
            rows = list(pool.map(grants if observe else measure.run, cases))
    writer = csv.DictWriter(sys.stdout, fieldnames=rows[0], lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)


if __name__ == "__main__":
    main()
