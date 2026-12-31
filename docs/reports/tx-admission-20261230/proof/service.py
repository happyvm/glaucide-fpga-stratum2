#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare the release timer to a simulation-only unbounded drain."""
from pathlib import Path
import subprocess
import sys
import tempfile
from run import extract

HERE = Path(__file__).resolve().parent


def checked(model, tb, target):
    target.mkdir()
    (target/'test.sv').write_text(model + '\n' + tb)
    subprocess.run(['iverilog', '-g2012', '-s', 'rounds', '-o', 'sim', 'test.sv'],
                   cwd=target, check=True)
    data = subprocess.check_output(['vvp', '-n', 'sim'], cwd=target, text=True, timeout=60)
    if 'FATAL' in data or 'ERROR:' in data:
        raise AssertionError(data)
    return data


def main():
    unit = extract(Path(sys.argv[1]))
    tb = (HERE/'rounds.sv').read_text()
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        ref = checked(unit, tb, base / 'reference')
        assert ref == (HERE/'rounds.csv').read_text()
        # If the drain stays closed until a terminal beat, the last credit
        # can never be replaced on timeout. A blocked source may then keep
        # the pending controls masked indefinitely. Test both outcomes.
        old = 'drain <= (drain - 14\'h1);'
        assert unit.count(old) == 1
        trial = unit.replace(old, 'drain <= drain;')
        first = tb.index('    // Counterexample')
        end = tb.index('    // No false retirement')
        instead = """
    clear();
    tick(4,0,0,0);
    repeat (16383) tick(0,0,1,0);
    tick(0,1,1,0);
    tick(0,0,1,1);
    reply(52,12,1);
    report("served_after_timeout");
    clear();
    tick(4,0,0,0);
    repeat (524288) tick(0,0,1,0);
    if (!mask || debt!=1 || taken) $fatal(1,"open despite a missing terminal beat");
    report("no_progress");
    clear();
"""
        raw = checked(trial, tb[:first]+instead+tb[end:], base / 'trial')
        assert raw.splitlines()[:3] == ref.splitlines()[:3]
        print(raw, end='')


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
