#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check that the lab and regression builds differ only in two RAM images."""

import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
INIT = re.compile(rb"    (cmac_(?:sub)?keys)\[([0-9]+)\] = 128'h[0-9a-f]{1,32};\n")


def check(source, dest):
    for line in (HERE.parent / "icmp4/inputs.sha256").read_text().splitlines():
        digest, name = line.split()
        ref = (source / name).read_bytes()
        candidate = (dest / name).read_bytes()
        if hashlib.sha256(ref).hexdigest() != digest:
            raise ValueError(f"{name} reference mismatch")
        if name.startswith("plain/"):
            if ref != candidate:
                raise ValueError(f"{name} clear build changed")
        else:
            changed = set()
            for a, b in zip(ref.splitlines(True), candidate.splitlines(True), strict=True):
                if a == b:
                    continue
                left, right = INIT.fullmatch(a), INIT.fullmatch(b)
                if not left or not right or left.groups() != right.groups():
                    raise ValueError(f"{name} unexpected RTL difference")
                if left.groups() in changed:
                    raise ValueError(f"{name} duplicated assignment")
                changed.add(left.groups())
            expected = {
                (ram, str(index).encode())
                for ram in (b"cmac_keys", b"cmac_subkeys")
                for index in range(1024)
            }
            if changed != expected:
                raise ValueError(f"{name} incomplete lab fixture")
        print(f"{hashlib.sha256(candidate).hexdigest()}  {name}")


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:]))
