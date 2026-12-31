# SPDX-License-Identifier: Apache-2.0
"""Check both Gray crossings and pointer distances on the 2048-word RX FIFO."""
import argparse
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
MODULE = "module arty_top_core_rx_path_data("


def check(root, source, task, expected, target="rx"):
    monitor = "monitor.svh" if target == "rx" else "word.svh"
    (root / "stage.sv").write_text(source + (HERE / monitor).read_text())
    proc = subprocess.run(["sby", "-f", target + ".sby", task], cwd=root,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    status = root / (target + "_" + task) / "status"
    if (not status.is_file() or status.read_text().split()[0] != expected
            or proc.returncode != (0 if expected == "PASS" else 2)):
        raise SystemExit(proc.stdout[-1800:] + f"\nExpected {expected} for {task}")
    print(target, task, expected, flush=True)
    for line in proc.stdout.splitlines():
        if "reached cover statement" in line or "failed assertion" in line:
            print(line.split("summary: ")[-1])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rtl", type=Path)
    parser.add_argument("--mutations", action="store_true")
    args = parser.parse_args()
    text = args.rtl.read_text()
    if text.count(MODULE) != 1:
        parser.error("expected a single RX data FIFO")
    start = text.index(MODULE)
    source = text[start:text.index("endmodule", start)]
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        (root / "rx.sby").write_bytes((HERE / "rx.sby").read_bytes())
        (root / "stage.sv").write_text(source + (HERE / "monitor.svh").read_text())
        result = subprocess.run(["yosys", "-s", HERE / "induct.ys"], cwd=root,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        if result.returncode or "Induction step proven: SUCCESS!" not in result.stdout:
            raise SystemExit(result.stdout[-1800:] + "\nPointer induction failed")
        print("induction PASS", flush=True)
        check(root, source, "cover", "PASS")
        # RAM contents survive warm reset. Drop the initialization only,
        # then verify the actual read/write logic for any initial contents.
        init = "  initial for (mem_i = 0; mem_i < 2048; mem_i = mem_i + 1) mem[mem_i] = 0;"
        if source.count(init) != 1:
            raise SystemExit("unexpected memory initialization")
        memory = source.replace(init, "")
        (root / "word.sby").write_bytes((HERE / "word.sby").read_bytes())
        check(root, memory, "prove", "PASS", "word")
        check(root, memory, "cover", "PASS", "word")
        if args.mutations:
            cases = [("rgray != wgray_r2", "rgray != wgray_r1"),
                     ("wgray <= (next_w ^ (next_w >> 12'h1));", "wgray <= next_w;")]
            for old, new in cases:
                if source.count(old) != 1:
                    raise SystemExit(f"ambiguous mutation: {old}")
                print(old, "->", new, flush=True)
                check(root, source.replace(old, new), "bmc", "FAIL")
            old = "word <= mem[rbin[10:0]];"
            new = "word <= mem[rbin[10:0] ^ 11'd1];"
            if memory.count(old) != 1:
                raise SystemExit("unexpected read address")
            print(old, "->", new, flush=True)
            check(root, memory.replace(old, new), "bmc", "FAIL", "word")


if __name__ == "__main__":
    main()
