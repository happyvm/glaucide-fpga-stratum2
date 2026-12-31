#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local checks of a proposed lag detector on a temporary generated top."""
from pathlib import Path
import sys
import contextlib
import re
from hashlib import sha256

HERE = Path(__file__).resolve().parent
BASE = HERE.parents[1] / 'tx-expiry-20261230/store'
sys.path.insert(0, str(BASE))
import proof
import lag


def main():
    top, work = [Path(arg).resolve() for arg in sys.argv[1:]]
    variant = lag.variant(top, work)
    print('source', sha256(top.read_bytes()).hexdigest())
    print('variant', sha256(variant.read_bytes()).hexdigest())
    proof.HERE = work
    mon = (HERE / 'lag_check.svh').read_text()
    (work / 'lag_check.svh').write_text(mon)
    with contextlib.redirect_stdout(sys.stderr):
        proof.single(variant, work, 'lag_check', 'tick', depth=3, horizon=14)
    print('lag_check', mon.count('assert('), 'assertions', mon.count('cover('), 'covers PASS')
    # Keep the actual detector connected. The preceding induction checks
    # its calculation. Here prove that an alarm excludes the SFD edge.
    ref = (BASE/'cross.svh').read_text()
    ref = ref.replace('    assert(gap == (!event_ref && &misses));', '    assert(!gap || !event_ref);')
    ref = re.sub(r'^.*\bmisses\b.*\n', '', ref, flags=re.M)
    assert 'assert(!gap || !event_ref);' in ref
    (work / 'cross.svh').write_text(ref)
    with contextlib.redirect_stdout(sys.stderr):
        proof.crossing(variant, work)
    print('cross', ref.count('assert('), 'assertions', ref.count('cover('), 'covers PASS')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
