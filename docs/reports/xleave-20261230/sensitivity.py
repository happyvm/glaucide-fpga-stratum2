#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Negative checks of the offline scorer using a saved 'promote' trace."""
from pathlib import Path
import sys
from score import verify


def check(path):
    lines = path.read_text().splitlines()
    result = verify(lines)
    assert result["old_hits"] == result["hits"] == 1 and result["server"] == 4

    def change(label, kind, ordinal, column, bit=0):
        indices = [i for i, line in enumerate(lines) if line.startswith("X02 " + kind + " ")]
        target = indices[ordinal]
        altered = lines.copy()
        if column is None:
            del altered[target]
        else:
            fields = lines[target].split()
            fields[column] = f"{int(fields[column], 16) ^ (1 << bit):x}"
            altered[target] = " ".join(fields)
        try:
            verify(altered)
        except AssertionError:
            print(label, "detected")
        else:
            raise AssertionError(f"undetected alteration of {label}")

    # The final four transmitted bursts are the four server responses.
    change("truncated burst", "TX", -1, None)
    change("physical FCS", "TX", -2, 3)
    change("SFD capture", "CAP", -4, 5)
    change("queued cookie", "COMMIT", -4, 4)
    change("client marker", "SEND", -4, 3, 139)
    change("CDC payload", "ACCEPT", -4, 3, 128)
    change("server index", "NET", -4, 5)
    change("RX identity", "DEC", -2, 4)
    change("main timestamp", "ROW", -2, 5)
    change("second-way timestamp", "ROW", -2, 8)
    change("selected timestamp", "T3", -2, 4)
    change("historical T3", "T3", -2, 3)


if __name__ == "__main__":
    check(Path(sys.argv[1]))
