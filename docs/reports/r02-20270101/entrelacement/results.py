#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all six SBY runs including the inherited P02 assertions."""

import hashlib
import sys
from pathlib import Path


def check(label, top, root):
    print(label, hashlib.sha256(top.read_bytes()).hexdigest())
    for name, count in [
        ("p02/words", 9),
        ("p02/dates", 9),
        ("p02/match", 1),
        ("p02/ways", 25),
        ("consume", 30),
        ("fence", 15),
    ]:
        path = root / name / "test"
        assert "successful proof by k-induction" in (path / "PASS").read_text()
        assert (path / "model/design_smt2.smt2").read_text().count(
            "; yosys-smt2-assert "
        ) == count
        print(name, count, "PASS")


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    compact, compact_work, sfd, sfd_work = map(Path, sys.argv[1:])
    check("compact", compact, compact_work)
    check("sfd", sfd, sfd_work)
