#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Prove the clear framing rule from accepted words on both generated servers."""

import re
import runpy
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = runpy.run_path(str(HERE.parents[2] / "s01-calendar-20270101/prove.py"))
SERVER = "arty_top_core_server"


def model(top):
    module = BASE["unit"](top.read_text(), SERVER).removesuffix("endmodule")
    # Same abstraction as the two-step framing proof. RAM contents are arbitrary.
    module = re.sub(r"^  initial for .*?;$", "", module, flags=re.MULTILINE)
    module = re.sub(
        r"^  initial begin.*?^  end$", "", module, flags=re.MULTILINE | re.DOTALL
    )
    assert "initial " not in module
    return "`undef FORMAL\n" + module


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for key, top in [("compact", compact), ("sfd", sfd)]:
        module = model(top)
        rtl = module + (HERE / "format.svh").read_text()
        BASE["check"](
            work,
            key,
            rtl,
            SERVER,
            3,
            None,
            ("(pos == 7'h2c)", "(pos == 7'h00)", 4),
        )
        folder = work / key
        (folder / "server.sv").write_text(module + "endmodule\n")
        subprocess.run(
            [
                "iverilog",
                "-g2012",
                "-s",
                "example",
                "-o",
                "sim",
                "server.sv",
                HERE / "example.sv",
            ],
            cwd=folder,
            check=True,
        )
        subprocess.run(["vvp", "sim"], cwd=folder, check=True)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
