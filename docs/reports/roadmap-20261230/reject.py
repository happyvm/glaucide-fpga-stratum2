# SPDX-License-Identifier: Apache-2.0
"""Negative CLI tests. Use only synthetic inputs and check for writes on error."""
import itertools
from pathlib import Path
import subprocess
import sys
import tempfile


def verify(exe, base):
    valid, absent, bad = [base / f"private-marker-{i}" for i in range(3)]
    valid.write_text("1 AES128 HEX:00000000000000000000000000000001\n")
    bad.write_text("1 AES128 HEX:invalid-marker\n")
    args = [f"--cmac-server-keys={p}" for p in (valid, absent, bad)]
    cases = [(args[1],), (args[2],), ("--cmac-server-keys", valid),
             ("--cmac-server-keys=",), ("--typo=private-marker",), ("second",)]
    for group in [args[:2], ["--fr-upstream", "--aconet-upstream", "--cmac-upstream"],
                  ["--stock-channels", "--full-metadata", "--full-selection-queues"]]:
        cases.extend(itertools.product(group, repeat=2))
    builds = ["--with-client", "--native32", "--split-clocks"]
    for i, flags in enumerate(cases):
        dest = base / str(i)
        for existing in (False, True):
            if existing:
                dest.mkdir()
                (dest / "arty_top.v").write_bytes(b"untouched")
            proc = subprocess.run([exe, dest, *builds, *flags], capture_output=True, timeout=30)
            if proc.returncode != 1 or not proc.stderr.startswith(b"top_gen: "):
                raise AssertionError(f"case {i} did not fail cleanly")
            if b"marker" in proc.stdout + proc.stderr or valid.read_bytes().strip() in proc.stderr:
                raise AssertionError(f"case {i} leaked input")
            if dest.exists() != existing or (existing and
                    (list(dest.iterdir()) != [dest / "arty_top.v"]
                     or (dest / "arty_top.v").read_bytes() != b"untouched")):
                raise AssertionError(f"case {i} changed output")
    print(f"PASS: {len(cases)} rejected commands with absent and existing output directories")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as work:
        verify(Path(sys.argv[1]).resolve(), Path(work))
