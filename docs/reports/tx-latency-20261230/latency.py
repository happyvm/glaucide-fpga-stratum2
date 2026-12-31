#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Extract timing in ns from the four existing split-clock Rust tests."""
import csv
import re
import sys
from collections import Counter

source = sys.stdin.read()
if 'test result: ok. 4 passed; 0 failed' not in source:
    raise SystemExit('Missing complete test run')
output = csv.writer(sys.stdout, lineterminator='\n')
output.writerow('ip signed metric phase echoes samples min_ns max_ns'.split())
counts = Counter()


def record(ip, signed, metric, phase, low, high, n=1, echoes=''):
    counts[metric] += int(n)
    output.writerow([ip, int(signed), metric, phase, echoes, n, f'{float(low):.3f}', f'{float(high):.3f}'])


phases = Counter()
for ip, flag, phase, load, error in re.findall(
        r'T1 IPv([46]) cmac=(true|false) Rx40([ab]) echoes=(\d+) err=([+\-.\d]+)ns', source):
    record(ip, flag == 'true', 'confirmed_t1', phase, error, error, echoes=load)
for ip, delta, plain, cmac in re.findall(
        r'IPv([46]) CMAC RX-to-TX SFD delta (\d+) ns, plain/signed T3 errors \[([^,]+), ([^\]]+)\]', source):
    phase = 'ab'[phases[ip]]
    phases[ip] += 1
    record(ip, True, 'extra_cmac', phase, delta, delta)
    record(ip, False, 'idle_t3', phase, plain, plain)
    record(ip, True, 'idle_t3', phase, cmac, cmac)
for ip, mode, low, high, n, alow, ahigh, active in re.findall(
        r'IPv([46]) (plain|CMAC): T3 - TX SFD for whole burst \[([^,]+), ([^\]]+)\] ns \((\d+) samples\); '
        r'echo active at RX end \[([^,]+), ([^\]]+)\] ns \((\d+) samples\)', source):
    record(ip, mode == 'CMAC', 'burst_t3', 'ab', low, high, n)
    record(ip, mode == 'CMAC', 'echo_active_t3', 'ab', alow, ahigh, active)
phases.clear()
for ip, mode, basic, first, second in re.findall(
        r'IPv([46]) (plain|CMAC): basic T3 error (\S+) ns, xleave T3 errors \[([^,]+), ([^\]]+)\]', source):
    phase = 'ab'[phases[ip, mode]]
    phases[ip, mode] += 1
    pair = sorted((float(first), float(second)))
    record(ip, mode == 'CMAC', 'baseline_t3', phase, basic, basic)
    record(ip, mode == 'CMAC', 'xleave_t3', phase, *pair, n=2)
if counts != dict(confirmed_t1=16, idle_t3=8, extra_cmac=4, burst_t3=32,
                  echo_active_t3=32, baseline_t3=8, xleave_t3=16):
    raise SystemExit(f'Unexpected test inventory: {counts}')
