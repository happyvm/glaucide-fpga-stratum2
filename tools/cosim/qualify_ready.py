#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Guard receiver-ready comparisons when there is no valid transfer.

Only rewrite the generated testbench, never the DUT or captured vectors.
The original strict comparison remains available alongside the result.
"""
import re
import sys
from pathlib import Path


def main():
    ports, original, output = map(Path, sys.argv[1:])
    directions = {fields[0]: fields[1] for line in ports.read_text().splitlines()
                  if len(fields := line.split()) >= 3}
    text = original.read_text()
    count = 0
    for name, direction in directions.items():
        if direction != "rxout" or not name.endswith("_ready"):
            continue
        valid = name.removesuffix("_ready") + "_valid"
        if directions.get(valid) != "rxin":
            raise ValueError(f"missing valid input for {name}")
        pattern = rf"(if \()([^\n]+?)( && {re.escape(name)} !== )"
        # Only a known zero is idle. X and Z must keep the original check.
        text, changes = re.subn(pattern, rf"\1\2 && ({valid} !== 1'b0)\3", text)
        if changes != 1:
            raise ValueError(f"expected one comparison for {name}, found {changes}")
        count += changes
    if not count:
        raise ValueError("no receiver-ready comparison to qualify")
    output.write_text(text)


if __name__ == "__main__":
    main()
