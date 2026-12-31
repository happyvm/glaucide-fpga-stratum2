#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check all cycle-by-cycle credit monitors and summarize every scenario."""
import csv
from pathlib import Path
import sys


def main():
    root = Path(sys.argv[1])
    out = csv.writer(sys.stdout, lineterminator='\n')
    fields = 'net_cycles peak v4 v6 eth drain hold success abort overlap remaining'.split()
    out.writerow(['suite', 'case', *fields])
    for name, count in [('entry', 57), ('load', 2), ('mix', 7)]:
        logs = sorted((root / name).rglob('*.log'))
        assert len(logs) == count, (name, len(logs))
        for log in logs:
            data = log.read_text()
            assert 'ERROR:' not in data and 'FATAL:' not in data
            line, = [s for s in data.splitlines() if s.startswith('BALANCE ')]
            values = list(map(int, line.split()[1:]))
            cycles, peak, ip4, ip6, eth, drain, hold, ok, abort, overlap, left = values
            assert cycles and ok and not left
            assert peak <= 27 and ip4 <= 11 and ip6 <= 11 and eth <= 5
            assert drain <= 16383 and hold <= 352
            out.writerow([name, log.relative_to(root/name).with_suffix(''), *values])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main()
