#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check split-only expiry, synchronizers, wiring, direct MII registers and SFD mode."""
import csv
from hashlib import sha256
from pathlib import Path
import re
import subprocess
import sys


def main():
    binary, work = map(lambda arg: Path(arg).resolve(), sys.argv[1:])
    work.mkdir(parents=True, exist_ok=False)
    keys = work / 'synthetic.keys'
    keys.write_text(''.join(f'{i} AES128 HEX:{i:032x}\n' for i in range(1, 1025)))
    native = ['--with-client', '--native32']
    split = native + ['--split-clocks', '--fr-upstream']
    signed = split + [f'--cmac-server-keys={keys}']
    profiles = {'server': [], 'native': native, 'plain': split, 'rtl': signed,
                'full': signed + ['--full-metadata']}
    out = csv.writer(sys.stdout, lineterminator='\n')
    out.writerow(['profile', 'modules', 'expiry', 'mac_sha256', 'store_sha256', 'sha256'])
    for name, args in profiles.items():
        dest = work / name
        subprocess.run([binary, dest, *args], stdout=sys.stderr, check=True)
        text = (dest / 'arty_top.v').read_bytes()
        top = text.decode()
        modules = dict(re.findall(r'(?ms)^module (\w+)\b(.*?^endmodule\n)', top))
        mac = modules['arty_top_mii_tx']
        store = modules['arty_top_core_tx_path_store']
        mode = int('--split-clocks' in args)
        assert f'assign sfd = ({mode} ? pre_sfd : o_sfd);' in mac
        assert f"assign cut = ((1'h{mode} & mute) & early);" in mac
        assert 'assign txd = o_txd;' in mac and 'assign tx_en = en;' in mac
        assert f"assign watch = (({mode} && {mode}) ? 1'b1 : 1'b0);" in store
        assert 'assign mute = invalid;' in store
        for port in ['phase1', 'phase2', 'cancel1', 'cancel2']:
            assert re.search(r'ASYNC_REG = "TRUE" \*\) reg (?:\[1:0\] )?'+port+' = ', store)
        for group, links in [
                ('arty_top', ['.tx_mute(mute)', '.mute(mute)']),
                ('arty_top_core', ['.mute(tx_mute)']),
                ('arty_top_core_tx_path', ['.mute(mute)'])]:
            assert all(modules[group].count(edge) == 1 for edge in links)
        out.writerow([name, len(modules), mode, sha256(('module arty_top_mii_tx'+mac).encode()).hexdigest(),
                      sha256(('module arty_top_core_tx_path_store'+store).encode()).hexdigest(), sha256(text).hexdigest()])


if __name__ == '__main__':
    main()
