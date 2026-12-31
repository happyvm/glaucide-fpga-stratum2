# SPDX-License-Identifier: Apache-2.0
"""Require real counterexamples on isolated copies of the early TX MAC."""
from pathlib import Path
import re
import subprocess
import sys


def main(work):
    src = (work / "checked.sv").read_text()
    if "localparam F_EARLY = 1'b1;" not in src:
        raise ValueError("use a split-clock launch proof")
    for mode in ("prove", "cover"):
        path = work / f"launch_{mode}"
        if not (path / "PASS").is_file() or (path / "src/checked.sv").read_text() != src:
            raise ValueError("run the unmodified checks first")
    port, = re.findall(r"^  assign sfd = .*?;$", src, re.M)
    faults = (
        ("late_port", port, "  assign sfd = o_sfd;"),
        ("payload", port, "  assign sfd = pre_sfd || (is_lo && txd == 4'hd);"),
        ("wide", port, "  assign sfd = pre_sfd || o_sfd;"),
        ("early", "cnt == 5'hf", "cnt == 5'he"),
        ("lost_marker", "o_sfd <= 1'b1;", "o_sfd <= 1'b0;"),
        ("lost_d", "o_txd <= 13;", "o_txd <= 5;"),
        ("tx_off", "o_txd <= 13;", "o_txd <= 13; en <= 0;"),
        ("reset", "if (rst_tx) begin", "if (rst_tx && !pre_sfd) begin"),
    )
    for name, old, new in faults:
        root = work / "mutants" / name
        root.mkdir(exist_ok=True, parents=True)
        if src.count(old) != 1 or old == new:
            raise ValueError(f"{name} source mismatch")
        (root / "checked.sv").write_text(src.replace(old, new))
        (root / "launch.sby").write_bytes((work / "launch.sby").read_bytes())
        proc = subprocess.run(["sby", "-f", "-j", "1", "launch.sby", "bad"],
                              cwd=root, text=True, capture_output=True, timeout=60)
        task = root / "launch_bad"
        if (proc.returncode != 2 or not (task / "FAIL").is_file()
                or not (task / "engine_0/trace.vcd").is_file()
                or "assertion" not in proc.stdout.lower()):
            raise RuntimeError(f"{name}\n{proc.stdout[-1800:]}\n{proc.stderr}")
        print(f"{name} detected", flush=True)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
