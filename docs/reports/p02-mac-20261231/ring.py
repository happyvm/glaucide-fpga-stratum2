#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check symbolic commit and retirement on the original SYS-side queue."""

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "tx-expiry-20261230/store"))
import proof

if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Run without -O")
    source, work = map(Path, sys.argv[1:])
    proof.HERE = HERE
    proof.single(
        source, work, "ring", "ok_e bad_e full cookie_data capv", depth=3, horizon=10
    )
    print("ring PASS base induction cover")
