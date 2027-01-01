#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Replay local synthetic test transactions and verify every transmitted tag."""
from pathlib import Path
import random
import subprocess as sp
import sys
from cryptography.hazmat.primitives.cmac import CMAC
from cryptography.hazmat.primitives.ciphers.algorithms import AES

HERE = Path(__file__).resolve().parent


def tag(key, data):
    mac = CMAC(AES(key))
    mac.update(data)
    return mac.finalize()


def run(original, candidate, keys, work, kind):
    work.mkdir()
    slots = {}
    for line in keys.read_text().splitlines():
        if line.strip() and not line.startswith('#'):
            slot, alg, value = line.split()
            if alg != 'AES128' or not value.startswith('HEX:'):
                raise ValueError('expected synthetic benchmark configuration')
            slots[int(slot)] = bytes.fromhex(value[4:])
    rng = random.Random(20261231)
    expected = []
    with (work/'vectors.txt').open('w') as stream:
        for i in range(192):
            family = i % 2
            signed = (i // 2) % 2
            version = 3 + ((i // 4) % 2)
            rx = 0x1234567700000000 + i
            header = bytes([version*8+3,0,6,0]) + rng.randbytes(36) + (rx-1).to_bytes(8,'big')
            request = header
            slot = [1,2,512,1024][(i // 8) % 4]
            if signed:
                length = [0,16,20,24,28,64,124,256,1404][(i // 8) % 9]
                if length:
                    request += bytes.fromhex('f914') + length.to_bytes(2,'big') + rng.randbytes(length-4)
                request += slot.to_bytes(4,'big') + tag(slots[slot],request)
            size = 68 if signed else 48
            print(f'{family} {len(request)} {size} {rx:x}', file=stream)
            print(' '.join(request[j:j+4].hex() for j in range(0,len(request),4)), file=stream)
            expected.append((slot if signed else 0, header, size, rx))
    for src, name in [(original,'gold'), (candidate,'trial')]:
        text = (src/'server.v').read_text().replace('module server(', f'module {name}(',1)
        (work/(name+'.v')).write_text(text)
    sp.run(['iverilog','-g2012','-D'+kind.upper(),'-s','compare','-o','sim',
            'gold.v','trial.v',HERE/'compare.sv'],check=True,cwd=work)
    sp.run(['vvp','sim'],check=True,cwd=work)
    responses = (work/'received.txt').read_text().splitlines()
    for i, (line, (slot, header, size, rx)) in enumerate(zip(responses, expected, strict=True)):
        msg = bytes.fromhex(line)
        if (len(msg) != size or msg[0] & 63 != (header[0] & 56) + 4 or msg[1] != 2 or
                msg[24:32] != header[40:] or int.from_bytes(msg[32:40],'big') != rx or
                msg[40:48] == bytes(8)):
            raise ValueError(f'header {i}')
        if slot and (int.from_bytes(msg[48:52],'big') != slot or msg[52:] != tag(slots[slot],msg[:48])):
            raise ValueError(f'signature {i}')
    print(f'PASS headers={len(responses)} independent_tags={sum(bool(x[0]) for x in expected)}')


if __name__ == '__main__':
    run(*map(Path,sys.argv[1:5]),sys.argv[5])
