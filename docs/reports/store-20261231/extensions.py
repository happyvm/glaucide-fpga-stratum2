#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""All-state two-step checks of NTP field framing in the generated receivers."""
from pathlib import Path
import re
import subprocess
import sys
from store import HERE, once

SCRIPT = """
read_verilog -sv -noautowire stage.sv
hierarchy -top arty_top_core_ROLE
proc
CUTS
delete -output w:*
setattr -unset init w:*
opt_clean -purge
memory_collect
opt_clean -purge
opt -full
check -assert
sat -timeout 90 -seq 2 -prove-skip 1 -prove checked 1
"""


def prove(work, model, role, fail=False):
    work.mkdir(parents=True)
    (work/'stage.sv').write_text(model)
    cuts = 'cutpoint w:key_read w:wire_id w:st' if role == 'server' else 'cutpoint w:st w:scan_ready w:sc_act w:pri w:key_id w:cmac_wire_id'
    with (work/'log').open('w') as stream:
        r = subprocess.run(['yosys', '-p', SCRIPT.replace('ROLE', role).replace('CUTS', cuts)], cwd=work,
                           stdout=stream, stderr=subprocess.STDOUT)
    log = (work/'log').read_text()
    if r.returncode or re.findall(r'SAT proof finished - .*?(SUCCESS|FAIL)!', log) != [
            'FAIL' if fail else 'SUCCESS']:
        raise ValueError((work, log[-300:]))
    print(work.parent.name, work.name, 'rejected' if fail else 'PASS', flush=True)


def main(top, plain, work):
    for profile, source in [('client', top), ('mixed', top), ('plain', plain)]:
        role = 'client' if profile == 'client' else 'server'
        text, = re.findall(r'^module arty_top_core_'+role+r'\(.*?(?=^endmodule$)',
                           source.read_text(), re.M | re.S)
        text = re.sub(r'^  initial for .*?;$', '', text, flags=re.M)
        text = re.sub(r'^  initial begin.*?^  end$', '', text, flags=re.M | re.S)
        if role == 'client':
            # Cover both upstream profiles, independent of the installed configuration.
            driver, = re.findall(r'^  assign cmac = .*?;$', text, re.M)
            text = once(text, driver, '  assign cmac = $anyconst;')
        text = '`define '+profile.upper()+'\n'+text+(HERE/'extensions.svh').read_text()
        prove(work/profile/'reference', text, role)
        changes = [('minimum', "words_i3 < 14'h4", "words_i3 < 14'h3"),
                   ('last', "words_i3 < 14'h7", "words_i3 < 14'h6"),
                   ('partial', "data[1:0] != 2'h0", "data[0] != 1'h0")]
        if profile != 'plain':
            changes += [('type', "(data[31:16] == 16'h2005", "(data[31:16] == 16'h2004"),
                        ('trailer', " - 11'h14);", " - 11'h10);")]
        for label, old, new in changes:
            prove(work/profile/label, once(text, old, new), role, True)


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
