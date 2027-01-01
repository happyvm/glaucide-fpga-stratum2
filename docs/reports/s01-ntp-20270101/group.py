#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Recheck timeout and group refresh on the current two generated profiles."""

import runpy
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / "retry-20261231/service.py"))


def main(compact, sfd, work):
    if not __debug__:
        raise RuntimeError("Enable assertions")
    for profile, top in (("compact", compact), ("sfd", sfd)):
        model = (
            prior["model"](top, 19).rsplit("endmodule", 1)[0]
            + (HERE / "group.svh").read_text()
        )
        prior["run"](work / profile, model, "prove")
    prior["main"](compact, work / "controls")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
