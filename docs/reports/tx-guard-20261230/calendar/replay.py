#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check tagged SyncState and LeapApply with Gregorian dates independent of RTL."""
from argparse import ArgumentParser
from datetime import datetime, timedelta
from pathlib import Path
import subprocess
import tempfile

HERE = Path(__file__).resolve().parent
NTP_ORIGIN = datetime(1900, 1, 1)
START = datetime(2000, 1, 1)
ERA = NTP_ORIGIN + timedelta(seconds=2**32)
END = START + timedelta(seconds=2**32)
DAY = timedelta(days=1)


def seconds(instant):
    delta = instant - NTP_ORIGIN
    return (delta.days * 86400 + delta.seconds) % 2**32


def vectors():
    # Test the first, penultimate and last day of every complete month.
    # January 2136 is the final complete month in this unfolding interval.
    day = START
    while day < END.replace(day=1, hour=0, minute=0, second=0):
        tomorrow = day + DAY
        last = tomorrow.day == 1
        if day.day == 1 or last or (tomorrow + DAY).day == 1:
            for synced in (1, 0):
                yield (day, tomorrow, tomorrow, tomorrow + DAY, last, synced)
        day = tomorrow
    # The wire timestamp wraps on an ordinary morning, not at midnight.
    next_midnight = ERA.replace(hour=0, minute=0, second=0) + DAY
    for synced in (1, 0):
        yield (ERA, ERA, next_midnight, next_midnight, False, synced)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('--before', action='store_true', help='expect no guard on the reference')
    args = parser.parse_args()
    cases = list(vectors())
    month_ends = {date for date, *_, last, _sync in cases if last}
    assert len(month_ends) == 136 * 12 + 1
    assert {day.month for day in month_ends} == set(range(1, 13))
    assert {datetime(year, 2, 29) for year in (2000, 2036, 2104)} <= month_ends
    assert datetime(2100, 2, 28) in month_ends
    expected = 0 if args.before else 2 * sum(last for *_, last, _sync in cases)
    with tempfile.TemporaryDirectory() as work:
        path = Path(work)
        with (path / 'vectors.txt').open('w', encoding='ascii') as out:
            for date, anchor, before, after, guard, synced in cases:
                print(f'{date:%Y%m%d} {seconds(anchor):08x} {seconds(before):08x} '
                      f'{seconds(after):08x} {int(guard)} {synced}', file=out)
        subprocess.run(['iverilog', '-g2012', '-s', 'calendar_guard', '-o', 'sim',
                        args.top.resolve(), HERE / 'bench.sv'], cwd=path, check=True, timeout=30)
        flags = ['+before'] if args.before else []
        proc = subprocess.run(['vvp', '-n', 'sim', *flags], cwd=path, stdout=subprocess.PIPE,
                              text=True, timeout=300)
        if proc.returncode:
            raise SystemExit(proc.stdout)
        result, = (line for line in proc.stdout.splitlines() if line.startswith('RESULT '))
        observed = tuple(map(int, result.split()[1:]))
        if observed != (len(cases), expected, expected):
            raise SystemExit(f'Unexpected trial or guard transition counts {observed}')
    print('first_month_end,last_month_end,month_ends,other_anchors,trials,guard_rises,guard_falls')
    print(f'{min(month_ends):%Y-%m-%d},{max(month_ends):%Y-%m-%d},{len(month_ends)},'
          f'{len(cases)//2-len(month_ends)},{observed[0]},{observed[1]},{observed[2]}')


if __name__ == '__main__':
    main()
