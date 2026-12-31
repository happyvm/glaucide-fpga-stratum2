# SPDX-License-Identifier: Apache-2.0
"""Observe exactly the traces seen by french_polls, then verify both IP multisets."""
from collections import Counter
from ipaddress import ip_address
from pathlib import Path
import sys
import tempfile
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from fr_profile import EXPECTED, mii


def check(dest):
    traces = {}
    simulate = mii.simulate

    def observe(generator, directory, *options):
        mode = "full" if "--full-metadata" in options else "compact"
        traces[mode] = simulate(generator, directory, *options)
        return traces[mode]

    verdict = "PASS"
    with tempfile.TemporaryDirectory(dir=dest) as tmp, patch.object(mii, "simulate", observe):
        try:
            mii.french_polls(dest / "generator", Path(tmp))
        except ValueError as exc:
            if str(exc) != "expected four distinct IPv4 upstreams":
                raise
            verdict = "FAIL " + str(exc)
    print(dest.name, "french_polls", verdict)
    for mode in ("full", "compact"):
        seen = Counter(str(ip_address(ip.dst)) for _, ip in mii.unicast(traces[mode]))
        result = "PASS" if seen == EXPECTED else "FAIL"
        print(dest.name, mode, result, "missing", dict(EXPECTED-seen), "extra", dict(seen-EXPECTED))


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve())
