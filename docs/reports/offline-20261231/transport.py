#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check witness counts and reject one independent fault per transport unit."""
from pathlib import Path
import subprocess
import sys


def main(work):
    for unit, count, before, after in [
        ('csum', 2, 'n <= (n + count);', "n <= n + 1'b1;"),
        ('ipv4_tx', 3, "ha << 128'h20", "ha << 128'h10"),
        ('ipv6_tx', 3, "hd << 128'h20", "hd << 128'h10"),
        ('udp4_rx', 3, "left <= (left - count);", 'left <= left;'),
        ('udp6_rx', 3, "m_sent <= (m_sent + count);", 'm_sent <= m_sent;'),
    ]:
        proof = work/'prove'/unit
        cover = work/'cover'/unit
        rtl = (proof/f'{unit}.v').read_text()
        if (cover/f'{unit}.v').read_text() != rtl or rtl.count(before) != 1:
            raise ValueError(f'input drift: {unit}')
        if (cover/unit/'PASS').read_text().count('reached cover statement') != count:
            raise ValueError(f'missing witness: {unit}')
        config = (proof/f'{unit}.sby').read_text().replace('mode prove', 'mode bmc').replace('depth 4', 'depth 20')
        fault = work/'fault'/unit
        fault.mkdir(parents=True)
        (fault/f'{unit}.v').write_text(rtl.replace(before, after))
        (fault/'negative.sby').write_text(config)
        with (fault/'run.log').open('w') as stream:
            result = subprocess.run(['sby', 'negative.sby'], cwd=fault, stdout=stream, stderr=subprocess.STDOUT, timeout=100)
        if result.returncode != 2 or not (fault/'negative/FAIL').exists():
            raise ValueError(f'fault not rejected: {unit}')
        print(unit, count, 'witnesses, fault rejected', flush=True)


if __name__ == '__main__':
    main(Path(sys.argv[1]))
