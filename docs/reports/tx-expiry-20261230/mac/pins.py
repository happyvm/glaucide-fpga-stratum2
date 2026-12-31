#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Drive three minimum-gap Ethernet frames and check every TX edge."""
import csv
from pathlib import Path
import subprocess
import sys
from zlib import crc32

HERE = Path(__file__).resolve().parent


def frame(length, index):
    # Local synthetic addresses and experimental EtherType. Include a real FCS.
    header = bytes.fromhex('02000000000102000000000288b5')
    body = header + bytes((31*index+i) % 256 for i in range(length-18))
    return body + crc32(body).to_bytes(4, 'little')


def drive(out, length, offset, held):
    # One isolated pulse in frame one or its gap, or mute held from its
    # last four bytes through the launch of the second frame. Frame three
    # proves the next slot is still usable after a wholly silent frame.
    frames = [frame(size, i) for i, size in enumerate((length, 94, 64))]
    stream = iter((b << 2) | ((i == len(f)-1) << 1) for f in frames for i, b in enumerate(f))
    data = next(stream)
    edges = 0

    def send(reset=False, mute=False, ready=False, mark=False, pin=None):
        nonlocal data, edges
        inputs = (reset << 12) | (mute << 11) | ((data is not None and not reset) << 10) | (data or 0)
        expected = (ready << 7) | (mark << 6) | (mark << 5) | (0 if pin is None else 16 | pin)
        out.write(f'{(inputs << 8) | expected:06x}\n')
        if ready:
            data = next(stream, None)
        edges += 1

    send(reset=True)
    for _ in range(23):
        send()
    for j, f in enumerate(frames):
        wire = b'\x55'*7 + b'\xd5' + f
        for i in range(len(wire)*2 + 24):
            mute = (j == 0 and (i == offset or (held and i > offset))) or (held and j == 1 and i == 0)
            hide = (j == 0 and offset <= 20 and i >= offset) or (held and j == 1)
            live = i < 2*len(wire)
            pin = (wire[i//2] >> (4*(i % 2))) & 15 if live and not hide else None
            send(mute=mute, ready=live and (i == 0 or (i >= 18 and i % 2 == 0)),
                 mark=i == 15, pin=pin)
    if data is not None:
        raise ValueError('incomplete stimulus')
    return edges


def main(work):
    rows = []
    with (work/'pins.hex').open('w') as stream:
        for length in (64, 134, 1518):
            end = 16+2*length
            offsets = range(end+24) if length == 64 else (0, 15, 16, 17, 18, 19, 20, 21, end-1, end, end+23)
            for held, positions in ((False, offsets), (True, range(end-8, end+24))):
                edges = sum(drive(stream, length, i, held) for i in positions)
                rows.append([length, 'held' if held else 'pulse', len(positions), edges])
    subprocess.run(['iverilog', '-g2012', '-s', 'pins', '-o', 'pins', 'dut.sv', HERE/'pins.sv'],
                   cwd=work, check=True, timeout=30)
    sim = subprocess.run(['vvp', '-n', 'pins'], cwd=work, text=True, timeout=45, stdout=subprocess.PIPE)
    log = sim.stdout
    if sim.returncode or f'PASS {sum(r[-1] for r in rows)}' not in log.splitlines():
        raise ValueError(log)
    writer = csv.writer(sys.stdout, lineterminator='\n')
    writer.writerow(['first_frame_bytes', 'mute', 'scenarios', 'edges'])
    writer.writerows(rows)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
