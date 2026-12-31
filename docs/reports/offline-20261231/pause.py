#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise delayed upstream completions using only the local Icarus model."""
from pathlib import Path
import csv
import subprocess
import zlib
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent/'tx-admission-20261230/polls'))
from run import TB, BOARD, CLIENT, ROUTER, replay, arp, send, eth


def build(top, folder, experiment):
    folder.mkdir(parents=True)
    prefix, _ = TB.read_text().split('  initial begin\n    repeat (12)')
    (folder/'tb.sv').write_text(prefix + (HERE/'pause.svh').read_text())
    with (folder/'gateway.hex').open('w') as stream:
        reply = arp.ArpPacket(arp.OP_REPLY, CLIENT, ROUTER, BOARD, replay.HOSTS[4][1])
        send(stream, eth.ETHERTYPE_ARP, reply.build())
    flags = ['-DPROTOTYPE'] if experiment else []
    subprocess.run(['iverilog', *flags, '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET', *replay.ordinary_flags(top),
                    '-s', 'arty_channels_tb', '-o', 'sim', top, 'tb.sv'], cwd=folder, check=True)


def prototype(rtl, restart=False):
    if restart:
        # On an expired *unconfirmed* poll, restart the slot and shared
        # interval at retirement. Confirmed timeouts keep their SFD base.
        for old, new in [
            ('assign tm_we = ', 'assign tm_we = (w_dl & tx_pending) | '),
            ('assign tm_wd = ', 'assign tm_wd = (w_dl & tx_pending) ? tm_fire : '),
            ('assign refresh = ', "assign refresh = ((w_dl & tx_pending) ? slot_bit : 4'b0) | "),
        ]:
            if rtl.count(old) != 1:
                raise ValueError(old)
            rtl = rtl.replace(old, new)
    for old, new in [
        ('  arty_top_core_lat lat(', '  wire observed_tick;\n  arty_top_core_lat lat(\n    .observed_tick(observed_tick),'),
        ('module arty_top_core_lat(', 'module arty_top_core_lat(\n  output observed_tick,'),
        ('  assign tick = (stable ^ prior);', '  assign tick = (stable ^ prior);\n  assign observed_tick = tick;'),
        ('  input stamp_present,', '  input observed_tick,\n  input stamp_present,'),
        ('    .stamp_present(client_present),', '    .observed_tick(observed_tick),\n    .stamp_present(client_present),'),
        ('  assign sc_dl_n = ', (HERE/'grace.svh').read_text() + '  assign sc_dl_n = can_expire & '),
    ]:
        if rtl.count(old) != 1:
            raise ValueError(old)
        rtl = rtl.replace(old, new)
    return rtl


def analyze(log, seconds, experiment, lost):
    frames, confirmations, deadlines = [], [], []
    last = -1
    for line in log.read_text().splitlines():
        fields = line.split()
        if line.startswith('CONFIRM '):
            confirmations.append(int(fields[2]))
        if line.startswith('EXPIRE '):
            deadlines.append(int(fields[2], 16))
        if line.startswith('TX '):
            cycle = int(fields[1])
            if cycle != last + 1:
                frames.append((cycle, []))
            frames[-1][1].append(int(fields[2], 16))
            last = cycle
    polls = []
    for cycle, symbols in frames:
        assert len(symbols) % 2 == 0
        data = bytes(a + 16*b for a, b in zip(symbols[::2], symbols[1::2]))
        assert data[:8] == b'\x55'*7 + b'\xd5'
        assert zlib.crc32(data[8:-4]) == int.from_bytes(data[-4:], 'little')
        if data[20:22] == b'\x08\x06':
            continue
        assert data[20:22] == b'\x08\x00' and data[31] == 17
        assert int.from_bytes(data[44:46], 'big') == 123 and (data[50] & 7) == 3
        polls.append((cycle + 15, data[38:42], data[90:98]))
    first = [row for row in polls if row[1] == polls[0][1]]
    duplicate = lost or (seconds >= 2 and not experiment)
    assert len(first) == 1 + duplicate and len({row[2] for row in first}) == len(first)
    if experiment == 2 and lost:
        lines = log.read_text().splitlines()
        limit, = [int(line.split()[1]) for line in lines if line.startswith('LIMIT ')]
        attempts = [line.split() for line in lines if line.startswith('POLL ') and line.split()[2] == '1']
        expiry, = [line.split() for line in lines if line.startswith('EXPIRE ') and line.split()[2] == '1']
        assert len(attempts) == 2 and int(attempts[1][1]) > limit
        assert int(attempts[1][3], 16) - int(expiry[3], 16) == 128
    else:
        assert len(polls) == (4 if seconds else 1) + duplicate
    assert deadlines.count(1) == int(duplicate)
    assert confirmations == [int(not duplicate)] + [1]*(len(polls)-1)
    assert any(line.startswith('STOP ') and line.endswith(' 0') for line in log.read_text().splitlines())
    delta = (first[1][0] - first[0][0])*40 if duplicate and not lost else ''
    if lost:
        lines = log.read_text().splitlines()
        first_wrap, = [int(line.split()[1]) for line in lines if line.startswith('FIRST ')]
        expiry, = [int(line.split()[1]) for line in lines if line.startswith('EXPIRE ') and line.split()[2] == '1']
        assert first_wrap < expiry
    return [int(experiment), int(lost), seconds, len(polls), len(first), len(deadlines), sum(confirmations), delta]


def main(top, folder):
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('grace lost seconds polls same_peer deadlines confirmed gap_ns'.split())
    folder.mkdir(parents=True)
    for experiment in (0, 1, 2):
        source = top
        if experiment:
            source = folder/f'candidate{experiment}.v'
            source.write_text(prototype(top.read_text(), experiment == 2))
        work = folder/str(experiment)
        build(source, work, experiment)
        cases = [0, 1, 2, 3, 16, 17] + (['lost'] if experiment else [])
        for case in cases:
            lost = case == 'lost'
            seconds = 2 if lost else case
            path = work/f'{case}.log'
            with path.open('w') as log:
                subprocess.run(['vvp', '-n', 'sim', f'+seconds={seconds}', *(['+lost'] if lost else []),
                                *(['+restart'] if experiment == 2 else [])], cwd=work,
                               check=True, stdout=log, stderr=subprocess.STDOUT, timeout=90)
            writer.writerow(analyze(path, seconds, experiment, lost))
            sys.stdout.flush()


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    main(*[Path(p).resolve() for p in sys.argv[1:]])
