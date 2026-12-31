# SPDX-License-Identifier: Apache-2.0
"""Compare the existing calendar property with a deterministic 50-boundary matrix."""
from datetime import date
import os
from pathlib import Path
import sys

dest = Path(sys.argv[1]).resolve()
os.environ["HYPOTHESIS_STORAGE_DIRECTORY"] = str(dest / "hypothesis")
os.environ["GLAUCIDE_PBT_SEED"] = "20261230"
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "property"))
import run as p

if not __debug__:
    raise SystemExit("Python assertions must be enabled")
p.engine = p.Probe(dest / "tests")
try:
    try:
        dict(p.PROPS)["leap_calendar"]()
    except AssertionError as exc:
        case, observed, expected = exc.args[0]
        if observed[:2] != (1, 2) or observed[-1] == expected:
            raise
        print("PROPERTY FAIL", *case, observed[-1], expected)
    else:
        print("PROPERTY PASS", p.RUNS["leap_calendar"])
    edges = [date(2000 + i // 12, 1 + i % 12, 1) for i in range(1, 49)]
    edges += [date(2036, 3, 1), date(2100, 3, 1)]
    bad = 0
    for edge in edges:
        for vote in (1, 2):
            for sec, expected in ((-86401, 0), (-86400, vote), (-1, vote), (0, 0)):
                t = p.timestamp(edge, sec)
                state, = p.status(p.frame(t, p.valid(t, leap=vote)))
                assert state[:2] == (1, 2), state
                if state[-1] != expected:
                    bad += 1
                    print("DIFF", edge, sec, vote, state[-1], expected)
    print("MATRIX", "FAIL" if bad else "PASS", bad, "of", len(edges)*8)
finally:
    p.engine.close()
