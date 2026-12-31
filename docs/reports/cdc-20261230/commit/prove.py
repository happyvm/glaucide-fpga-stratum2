# SPDX-License-Identifier: Apache-2.0
"""Isolate commit handshakes and Gray read updates in the generated TX store."""
import argparse
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent


def run(root, module, task, expected="PASS"):
    # Disable the original store's FORMAL assertions since we deliberately
    # free cptr and snd. No handshake or Gray register is rewritten.
    source = "`undef FORMAL\n" + module + (HERE / "monitor.svh").read_text()
    (root / "stage.sv").write_text(source)
    (root / "commit.sby").write_bytes((HERE / "commit.sby").read_bytes())
    proc = subprocess.run(["sby", "-f", "commit.sby", task], cwd=root,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    status = root / ("commit_" + task) / "status"
    if (not status.is_file() or status.read_text().split()[0] != expected
            or proc.returncode != (0 if expected == "PASS" else 2)):
        raise SystemExit(proc.stdout[-2500:] + f"\nExpected {expected} for {task}")
    print(task, expected, flush=True)
    for line in proc.stdout.splitlines():
        if "reached cover statement" in line or "failed assertion" in line:
            print(line.split("summary: ")[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    text = args.rtl.read_text()
    top = "module arty_top_core_tx_path_store("
    if text.count(top) != 1:
        parser.error("expected a single TX store")
    start = text.index(top)
    module = text[start:text.index("endmodule", start)]
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        run(root, module, "prove")
        run(root, module, "cover")
        if args.mutations:
            cases = [
                ("if (offer) begin", "if (cx != cptr) begin"),
                ("cpt <= cx;", "cpt <= cptr;"),
                ("rgray <= (rp1 ^ (rp1 >> 11'h1));", "rgray <= rp1;"),
            ]
            for old, new in cases:
                if module.count(old) != 1:
                    raise SystemExit(f"ambiguous mutation: {old}")
                print(old, "->", new, flush=True)
                run(root, module.replace(old, new), "bmc", "FAIL")


if __name__ == "__main__":
    main()
