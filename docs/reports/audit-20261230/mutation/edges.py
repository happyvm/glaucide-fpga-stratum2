# SPDX-License-Identifier: Apache-2.0
"""Keep the same simulation alive as UTC crosses midnight. Exercise jitter ties too."""
from dataclasses import replace
from datetime import date
import os
from pathlib import Path
import sys

dest = Path(sys.argv[1]).resolve()
os.environ["HYPOTHESIS_STORAGE_DIRECTORY"] = str(dest / "hypothesis")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "property"))
import run as p

if not __debug__:
    raise SystemExit("Python assertions must be enabled")
p.engine = p.Probe(dest / "tests")
try:
    if dest.name in ("B", "S11"):
        for edge in (date(2000, 2, 1), date(2036, 3, 1), date(2100, 3, 1)):
            for vote in (1, 2):
                for opening in (True, False):
                    start = p.timestamp(edge, -86400 if opening else 0)
                    t = start - 172
                    events = [p.frame(t, p.valid(t, leap=vote))]
                    events += [p.frame(start + i*172, corrected=t, cycles=1) for i in range(24)]
                    before, *after = p.status(*events)
                    assert before[:2] == (1, 2) and before[-1] == (0 if opening else vote)
                    assert all(x[:2] == (1, 2) for x in after)
                    assert after[-1][-1] == (vote if opening else 0)
                    print("OPEN" if opening else "CLOSE", edge, vote,
                          "".join(str(row[-1]) for row in after))
    if dest.name in ("B", "S10"):
        t = 5000 * p.Q
        count = 0
        for precision in range(256):
            pr = precision if precision < 128 else precision - 256
            floor = 1 << max(0, min(32, 32 + pr))
            for jitter in (0, floor-1, floor, floor+1, p.MASK):
                s = replace(p.valid(t), jitter=jitter)
                state, = p.status(p.frame(t, s, prec=precision))
                assert state == p.expected(s, t, t, precision), (precision, jitter, state)
                count += 1
        print("JITTER PASS", count)
finally:
    p.engine.close()
