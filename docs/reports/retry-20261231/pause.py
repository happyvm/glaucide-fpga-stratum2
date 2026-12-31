#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay lot 24 on the generated client. Only the testbench is adapted."""
import csv
import importlib.util
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
OLD = HERE.parent/'offline-20261231'
spec = importlib.util.spec_from_file_location('reference', OLD/'pause.py')
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)


def replay(top, work):
    work.mkdir(parents=True)
    prefix, _ = reference.TB.read_text().split('  initial begin\n    repeat (12)')
    tb = (OLD/'pause.svh').read_text()
    for before, after, count in [
        ('dut.core.client.progress', 'dut.core.lat.progress', 2),
        ('dut.core.client.sampled', 'dut.core.client.tx_sampled', 1),
        ('dut.core.client.mature', 'dut.core.client.tx_mature', 1),
        ('    repeat(2000) @(negedge net);\n    $display("RESUME',
         '''    repeat(2000) @(negedge net);
    if (!dut.core.client.awaiting_tx[0] || dut.core.client.tx_mature[0])
        $fatal(1,"retired before TX restart");
    $display("RESUME''', 1),
    ]:
        if tb.count(before) != count:
            raise ValueError(before)
        tb = tb.replace(before, after)
    (work/'tb.sv').write_text(prefix + tb)
    with (work/'gateway.hex').open('w') as stream:
        r = reference
        reply = r.arp.ArpPacket(r.arp.OP_REPLY, r.CLIENT, r.ROUTER, r.BOARD, r.replay.HOSTS[4][1])
        r.send(stream, r.eth.ETHERTYPE_ARP, reply.build())
    subprocess.run(['iverilog', '-DPROTOTYPE', '-g2012', '-DGLAUCIDE_SEPARATE_PHY_RESET',
                    *r.replay.ordinary_flags(top), '-s', 'arty_channels_tb', '-o', 'sim', top, 'tb.sv'],
                   cwd=work, check=True)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow('lost seconds polls same_peer deadlines confirmed gap_ns'.split())
    with (OLD/'pause.csv').open() as stream:
        for row in csv.DictReader(stream):
            if row['grace'] != '2':
                continue
            lost, seconds = int(row['lost']), int(row['seconds'])
            log = work/f'{seconds}-{lost}.log'
            with log.open('w') as out:
                subprocess.run(['vvp', '-n', 'sim', f'+seconds={seconds}', '+restart',
                                *(['+lost'] if lost else [])], cwd=work, check=True,
                               stdout=out, stderr=subprocess.STDOUT, timeout=100)
            result = r.analyze(log, seconds, 2, lost)
            if list(map(str, result)) != list(row.values()):
                raise ValueError(result)
            writer.writerow(result[1:])


if __name__ == '__main__':
    if not __debug__:
        raise SystemExit('Python assertions required')
    replay(*[Path(p).resolve() for p in sys.argv[1:]])
