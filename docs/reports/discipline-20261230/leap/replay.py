#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the split-profile control loop, from synthetic samples to the actual accumulator."""
import argparse
import csv
from pathlib import Path
import re
import subprocess
import sys

HERE = Path(__file__).resolve().parent
# Relative to the nominal FIN2 cycle, phase covers MUL1, SHR, MUL2, FIN, FIN2, IDLE.
PHASES = {-40: 1, -23: 2, -9: 3, -8: 3, -2: 3, -1: 4, 0: 5, 1: 0, 5: 0}
COLUMNS = 'pulses pi_cycle li_cycle phase apply_ns alarm_ns return_cycles positive_cycles late_cycles fast_positive_cycles relock_ns freq trim'.split()


def extract(top, work, before):
    src = top.read_text()
    modules = {name: code for code, name in re.findall(
        r'^(module (arty_top_[\w]+)\b.*?^endmodule)', src, re.M | re.S)}
    core = modules['arty_top_core']

    def span(start, end):
        pos = core.index(start)
        return core[pos:core.index(end, pos)]

    # Keep the actual top-level wires, channels and instance connections.
    wiring = (
        span('  wire [95:0] time_rw;', '  wire [37:0] raw_words_tx_data;') +
        span('  wire stepped;', '  wire [63:0] route_lat;') +
        span('  wire [379:0] smp_tx_data;', '  wire arp_tie0;') +
        span('  arty_top_core_command_receive command_receive(', '  arty_top_core_cfg cfg(') +
        span('  arty_top_core_clock clock(', '  arty_top_core_word_rx_cross word_rx_cross(') +
        span('  arty_top_core_sync sync(', '  arty_top_core_rx_path rx_path('))
    used = set()

    def descend(code):
        for name in re.findall(r'^  (arty_top_\w+) ', code, re.M):
            if name not in used:
                used.add(name)
                descend(modules[name])

    descend(wiring)
    bench = (HERE / 'bench.sv').read_text().replace('    // DUT', wiring)
    text = '\n\n'.join(modules[name] for name in sorted(used))
    work.mkdir(parents=True, exist_ok=True)
    (work / 'test.sv').write_text('`timescale 1ns/1ps\n' + text + '\n' + bench)
    flags = [] if before else ['-DNOTICE']
    if 'wire closing;' in modules['arty_top_core_sync_engine_state']:
        flags.append('-DTX_GUARD')
    subprocess.run(['iverilog', '-g2012', '-Wall', *flags, '-s', 'bench', '-o', 'test', 'test.sv'],
                   cwd=work, check=True, timeout=30)
    return work / 'test'


def check(exe, phase, li, delay, before):
    # The first NSET event sets the UTC clock. Shifting that offset by four
    # 100 MHz ticks moves the boundary by one 25 MHz cycle. Check actual
    # coincidence rather than assuming this timing still holds.
    ticks = (25680 if phase == 0 else 25684) + 4 * delay
    proc = subprocess.run(['vvp', str(exe), f'+phase={phase}', f'+li={li}', f'+ticks={ticks}'],
                          stdout=subprocess.PIPE, text=True, timeout=30)
    if proc.returncode:
        raise RuntimeError(proc.stdout)
    line, = [line for line in proc.stdout.splitlines() if line.startswith('RESULT ')]
    row = dict(zip(COLUMNS, map(int, line.split()[1:]), strict=True))
    info = (phase, li, delay, row)
    # Independent PI oracle. A fresh first sample with 2,000,000 units of
    # offset at poll 6 contributes only the proportional part of the trim.
    proportional = (2_000_000 * 720_575_940) >> (24 + 6 + 1)
    if not li:
        assert row['pulses'] == 1 and row['freq'] == 0 and row['trim'] == proportional, info
        assert row['positive_cycles'] > 500 and row['fast_positive_cycles'] > 2000, info
        return row
    assert row['pulses'] == 2 and row['li_cycle'] - row['pi_cycle'] == 56 + delay, info
    assert row['phase'] == PHASES[delay], info
    feedback = 7 if phase else 8
    assert row['return_cycles'] == feedback and row['apply_ns'] == 80 + (phase or 10), info
    assert row['alarm_ns'] == (200 if phase else 220) and row['relock_ns'] > 0, info
    assert row['positive_cycles'] == max(0, delay) + row['late_cycles'], info
    assert row['fast_positive_cycles'] == 4 * row['positive_cycles'], info
    if before:
        if li == 1:
            assert row['late_cycles'] == max(0, feedback + min(0, delay)), info
            assert row['freq'] == -proportional, info
        else:
            assert row['late_cycles'] > 3000 and row['freq'] == -(proportional >> 6), info
    else:
        assert row['late_cycles'] == 0 and row['freq'] == 0, info
    assert row['trim'] == row['freq'] - proportional, info
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--before', action='store_true', help='require the original failure signatures')
    args = parser.parse_args()
    exe = extract(args.top, args.work.resolve(), args.before)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['phase_ns', 'li', 'relative_fin2'] + COLUMNS)
    for phase in (0, 3):
        for li in (0, 1, 2):
            for delay in PHASES if li else [0]:
                row = check(exe, phase, li, delay, args.before)
                writer.writerow([phase, li, delay] + list(row.values()))
                sys.stdout.flush()


if __name__ == '__main__':
    main()
