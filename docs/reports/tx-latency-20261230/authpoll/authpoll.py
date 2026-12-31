#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Exercise the signed upstream grant using two public fixture netlists."""
import argparse
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys

import ipv6

ROOT = next(parent for parent in Path(__file__).resolve().parents
            if (parent / 'tools/mixed/check_arty_channels.py').is_file())
BASE = ROOT / 'docs/reports/tx-latency-20261230/up'
# Byte-for-byte pinning to public synthetic fixtures. Do not copy arbitrary
# round keys from another project, board or deployment.
PLAIN = '31f67ad43e228ba0a70d78c6989aef869605e2460e0cbcf21f8763a090882cfe'
SIGNED = 'ebe876b229ff6acded7ac22caef51a4f3f0d842d04c6f62719e6252942d537c1'


def unique(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f'expected one matching fragment {old[:40]!r}')
    return source.replace(old, new)


def client(source, expected):
    (block,) = re.findall(r'(?ms)^module arty_top_core_client\(.*?^endmodule\n', source)
    if sha256(block.encode()).hexdigest() != expected:
        raise ValueError('unknown generated client, expected the public simulation fixture')
    return block


def instrument(top, donor):
    plain = client(top, PLAIN)
    signed = client(donor, SIGNED)
    assert plain.partition(');')[0] == signed.partition(');')[0]
    hybrid = plain
    for target in ('key_id', 'rk0', 'rk', 'subkey', 'aes_word'):
        pattern = rf'(?m)^  assign {target} = .*;$'
        (old,) = re.findall(pattern, plain)
        (new,) = re.findall(pattern, signed)
        if target == 'aes_word':
            assert old.replace('aes_word = (0 ?', 'aes_word = (1 ?') == new
        hybrid = unique(hybrid, old, new)
    assert len(plain) == len(hybrid)
    assert sum(a != b for a, b in zip(plain.splitlines(), hybrid.splitlines(), strict=True)) == 5
    return unique(top, plain, hybrid)


def bench(work, v6):
    # Reuse the MII driver, with a different expectation for the poll bytes.
    src = (BASE / 'collision.py').read_text()
    start = src.index('ROOT = next(')
    end = src.index('X = ROOT', start)
    src = src[:start] + f'ROOT = Path({str(ROOT)!r})\n' + src[end:]
    src = unique(src, '            assert datagram.payload == ntp.NtpPacket(poll=6, precision=-24, xmit_ts=pkt.xmit_ts).build()',
        '''            from tools.mixed.check_server_cmac import mac
            header = ntp.NtpPacket(poll=6, precision=-24, xmit_ts=pkt.xmit_ts).build()
            assert datagram.payload == header + (1).to_bytes(4, 'big') + mac(header, 1)''')
    tb = (BASE / 'collision.svh').read_text()
    tb = unique(tb, '    if (dut.core.uarb4.t1) $display', '''    if (dut.core.uarb4.t1 && dut.core.uarb4.poll!==192)
      $fatal(1,"signed poll did not request 192 network cycles");
    if (dut.core.uarb4.t1) $display''')
    if v6:
        src, tb = ipv6.configure(src, tb, unique)
    (work / 'collision.py').write_text(src)
    (work / 'collision.svh').write_text(tb)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('top', type=Path)
    parser.add_argument('donor', type=Path)
    parser.add_argument('work', type=Path)
    parser.add_argument('--ipv6', action='store_true')
    parser.add_argument('--cases', nargs='+', default=['edge', 'duel', 'overtake', 'early', 'late'])
    parser.add_argument('--phase', type=int, default=8)
    parser.add_argument('--max-error-ns', type=float)
    args = parser.parse_args()
    if not __debug__:
        parser.error('enable Python assertions')
    work = args.work.resolve()
    if work == BASE.resolve() or work == Path(__file__).resolve().parent:
        parser.error('choose a scratch directory separate from the benchmark sources')
    work.mkdir(parents=True, exist_ok=True)
    rtl = instrument(args.top.read_text(), args.donor.read_text())
    if args.ipv6:
        rtl = ipv6.address(rtl, unique)
    path = work / 'instrumented.v'
    if path in (args.top.resolve(), args.donor.resolve()):
        parser.error('the work directory must be separate from input files')
    path.write_text(rtl)
    print(f'SHA256 {sha256(rtl.encode()).hexdigest()} instrumented.v', file=sys.stderr)
    bench(work, args.ipv6)
    flags = [] if args.max_error_ns is None else ['--max-error-ns', str(args.max_error_ns)]
    subprocess.run([sys.executable, '-B', work / 'collision.py', path, work,
                    '--phase', str(args.phase), '--cases', *args.cases,
                    *flags], check=True)


if __name__ == '__main__':
    main()
