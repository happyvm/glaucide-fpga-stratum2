#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Sequential metadata fit for the server and both UDP transmitters."""
from pathlib import Path
import re
import subprocess
import sys
from channels import channels
from producers import miter
from store import once

SCRIPT = """
read_verilog -sv -noautowire test.sv
hierarchy -auto-top
flatten
proc
CUTS
delete -output w:*
opt_clean -purge
memory_collect
cutpoint t:$mem_v2
opt_clean -purge
opt -full
check -assert
sat -timeout 90 -seq 1 -set domain 1 -prove invariant 1
setattr -unset init w:*
sat -timeout 90 -seq 1 -set domain 1 -set invariant 1 -set sends_NAME 1 -show sends_NAME
sat -timeout 90 -seq 2 -set domain 1 -set-at 1 invariant 1 -prove-skip 1 -prove invariant 1
"""


def check(work, name, model, faulty=False):
    work.mkdir(parents=True)
    (work/'test.sv').write_text(model)
    cuts = ('cutpoint w:go w:key_read w:wire_id w:aes_state w:wire_tag w:stale w:hash_ready'
            if name == 'rm' else '')
    script = SCRIPT.replace('CUTS', cuts).replace('NAME', name)
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys', '-p', script], cwd=work, stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    answers = re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log)
    if r.returncode or 'SAT solving finished - model found:' not in log or answers != [
            'SUCCESS', 'FAIL' if faulty else 'SUCCESS']:
        raise ValueError((work, answers, log[-300:]))
    print(work.name, 'rejected' if faulty else 'PASS', flush=True)


def main(top, work):
    rtl = top.read_text()
    lookup = {item[0]:item for item in channels(rtl)}
    for unit in ('server', 'udp4_tx', 'udp6_tx'):
        text, (name,) = miter(rtl, unit, lookup)
        text = re.sub(r'^  initial for .*?;$', '', text, flags=re.M)
        text = re.sub(r'^  initial begin.*?^  end$', '', text, flags=re.M | re.S)
        if name == 'rm':
            guard = """(* keep *) wire domain = pre;
(* keep *) wire invariant = fits_rm && (is_idle ||
    rm_unpack(rm_compact_tx_data,1) == reply_meta_data);
"""
            fault = ('m_dst <= n_dst;', 'm_dst <= n_src;')
        else:
            # At the NTP/UDP boundary, accepted messages have exactly the declared
            # 48 or 68 bytes. No constraint on header/data stalls or IPv4 destination.
            guard = """(* keep *) wire domain = pre && (!take_p ||
    (payload_data[5:2] == 15 && payload_data[1] == (n+4 == len)));
(* keep *) wire invariant = fits_NAME && st != 7 && (is_idle ||
    ((len == 48 || len == 68) && (is_coll ? (n < len && n[1:0] == 0) : n == len)
     ADDRESS));
""".replace('NAME', name)
            addr = '&& (sip == local_ll || sip == local_gua)' if name == 'ut6r' else ''
            if addr:
                for signal in ('local_ll', 'local_gua'):
                    value, = re.findall(r'^  assign '+signal+r" = (128'b[01]+);", rtl, re.M)
                    addr = addr.replace(signal, value)
            guard = guard.replace('ADDRESS', addr)
            fault = ('n <= (n + count);', 'n <= (n + 1);')
        model = once(text, 'endmodule', guard+'endmodule')
        check(work/name, name, model)
        check(work/(name+'-fault'), name, once(model, *fault), True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
